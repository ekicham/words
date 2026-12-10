import json
import tempfile
import unittest
import asyncio
import hashlib
import sqlite3
import sys
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
from app import App, ROOT, earned_total
from cloudflare.ranks import tier_for_points


class RankTests(unittest.TestCase):
    def test_inclusive_cutoffs_and_highest_tier(self):
        thresholds = [(1200, '热血青铜', 'bronze'), (3000, '不屈白银', 'silver'),
                      (4500, '英勇黄金', 'gold'), (6000, '坚韧铂金', 'platinum'),
                      (7500, '不朽星钻', 'diamond'), (9000, '荣耀皇冠', 'crown'),
                      (10000, '超级王牌', 'ace'), (15000, '无敌战神', 'conqueror')]
        previous = None
        for points, name, file in thresholds:
            with self.subTest(points=points):
                self.assertEqual(tier_for_points(points - 1), previous)
                expected = {'name': name, 'badge': '/rank-badges/' + file + '.png'}
                if file in ('ace', 'conqueror'):
                    expected['entrance'] = True
                self.assertEqual(tier_for_points(points), expected)
                previous = expected
        self.assertEqual(tier_for_points(25000), previous)

class ResourceTests(unittest.TestCase):
    def test_score_reads_items_created_before_dictation_migration(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE sessions (id TEXT, position INTEGER);
            CREATE TABLE items (session_id TEXT, position INTEGER, solved INTEGER, tries INTEGER, hinted INTEGER);
            INSERT INTO sessions VALUES ('s',2);
            INSERT INTO items VALUES ('s',0,1,1,0), ('s',1,1,2,1), ('s',2,1,1,0);
        """)
        self.assertEqual(earned_total(db, has_result=False), 12)

    def test_score_aggregates_only_solved_completed_items(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE sessions (id TEXT, position INTEGER);
            CREATE TABLE items (
                session_id TEXT, position INTEGER, solved INTEGER, tries INTEGER, hinted INTEGER, result TEXT
            );
            INSERT INTO sessions VALUES ('s',4);
        """)
        self.assertEqual(earned_total(db), 0)
        db.executescript("""
            INSERT INTO items VALUES
                ('s',0,1,1,0,''),
                ('s',1,1,2,0,''),
                ('s',2,1,3,0,''),
                ('s',3,1,1,1,''),
                ('s',4,1,1,0,'correct'),
                ('s',5,1,1,0,''),
                ('s',6,0,1,0,'wrong');
        """)
        self.assertEqual(earned_total(db), 32)

    def test_injected_resources_and_china_day(self):
        resources = {
            'phonetics': {'entries': {}}, 'textbook_phonetics': {}, 'course': [],
            'books': [json.loads((ROOT/'data/books/pep-3-a.json').read_text())],
        }
        with tempfile.TemporaryDirectory() as folder:
            app = App(Path(folder)/'test.db', resources=resources, day_offset_hours=8)
            self.assertEqual(len(app.bootstrap()['books']), 1)
            app.now = lambda: 1767198600  # 2025-12-31 16:30 UTC -> Jan 1 China
            self.assertEqual(app.completed_words('today')['date'], '2026-01-01')
            self.assertEqual(app.phonetics_lesson.course, [])

class AssessmentTests(unittest.TestCase):
    def test_two_phase_dedup_and_completion(self):
        from test_phonetics import recording
        with tempfile.TemporaryDirectory() as folder:
            app = App(Path(folder)/'test.db', seed=False)
            lesson = app.phonetics_lesson
            lesson.configure(dict(secret_id='AKIDtest', secret_key='secret-test'))
            test = lesson.start(dict(accent='uk', count=10, consent=True))
            body = dict(position=0, request_id='one', audio=recording())
            pending, result = lesson.begin_action(test['id'], 'assess', body)
            self.assertIsNone(result)
            self.assertTrue(pending['audio'])
            with self.assertRaisesRegex(ValueError, '正在评测'):
                lesson.begin_action(test['id'], 'assess', body)
            state = lesson.complete_assessment(pending, {'score': 90}, '')
            self.assertEqual(state['position'], 1)
            pending, state = lesson.begin_action(test['id'], 'assess', body)
            self.assertIsNone(pending)
            self.assertEqual(state['position'], 1)

class AuthTests(unittest.TestCase):
    def test_password_hash_respects_production_crypto_limit(self):
        from cloudflare.auth import webcrypto_password_hash, password_parameters, encode_password_hash
        calls = []
        async def import_key(_format, data, *_args): return data
        async def derive_bits(options, key, bits):
            calls.append(options['iterations'])
            if options['iterations'] > 100_000:
                raise RuntimeError('Cloudflare production PBKDF2 iteration limit exceeded')
            return hashlib.pbkdf2_hmac('sha256', key, options['salt'], options['iterations'], bits // 8)
        runtime = SimpleNamespace(
            crypto=SimpleNamespace(subtle=SimpleNamespace(importKey=import_key, deriveBits=derive_bits)),
            Object=SimpleNamespace(fromEntries=dict),
            Uint8Array=SimpleNamespace(new=lambda data: SimpleNamespace(to_bytes=lambda: data)))
        with patch.dict(sys.modules, {'js':runtime, 'pyodide.ffi':SimpleNamespace(to_js=lambda value, **kwargs: value)}):
            digest = asyncio.run(webcrypto_password_hash('a strong password', '00'*16))
        expected = hashlib.pbkdf2_hmac('sha256', b'a strong password', bytes(16), 100_000).hex()
        self.assertEqual(digest, expected)
        self.assertEqual(calls, [100_000])
        self.assertEqual(password_parameters(encode_password_hash(digest)), (100_000, digest))
        self.assertEqual(password_parameters('a'*64), (600_000, 'a'*64))
        with self.assertRaises(ValueError): password_parameters('pbkdf2_sha256$1$'+'a'*64)

    def test_signed_sessions_reject_tampering_expiry_and_key_rotation(self):
        from cloudflare.auth import issue_session, verify_session
        token = issue_session('a'*32, 's'*32, now=100)
        self.assertEqual(verify_session(token, 's'*32, now=101), 'a'*32)
        self.assertIsNone(verify_session(token+'x', 's'*32, now=101))
        self.assertIsNone(verify_session(token, 't'*32, now=101))
        self.assertIsNone(verify_session(token, 's'*32, now=100+8*86400))
    def test_password_hash_and_account_validation(self):
        from cloudflare.auth import password_hash, valid_account
        self.assertEqual(password_hash('a strong password', '00'*16), password_hash('a strong password', '00'*16))
        self.assertNotEqual(password_hash('a strong password', '00'*16), password_hash('wrong password', '00'*16))
        self.assertTrue(valid_account('alice-1', 'long password 12'))
        self.assertFalse(valid_account('../alice', 'long password 12'))
        self.assertFalse(valid_account('alice', 'short'))

if __name__ == '__main__': unittest.main()
