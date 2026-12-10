"""Real workerd integration checks. Run against a local wrangler dev only.
Creates two disposable accounts in the local .wrangler database, never real data.
"""
import http.cookiejar
import json
from pathlib import Path
import secrets
import urllib.request
import urllib.error
from cloudflare.ranks import BADGE_PATHS

BASE = 'http://127.0.0.1:8787'
class Client:
    def __init__(self):
        self.jar=http.cookiejar.CookieJar()
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(self.jar))
    def call(self,path,body=None,origin=None,headers=None):
        h={'Origin':origin if origin is not None else BASE,**(headers or {})}
        if body is not None:h['Content-Type']='application/json'
        req=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,headers=h)
        try:r=self.opener.open(req,timeout=60)
        except urllib.error.HTTPError as e:r=e
        raw=r.read()
        data=json.loads(raw) if 'application/json' in r.headers.get('Content-Type','') else raw
        return r.status,data,r.headers
    def ok(self,path,body=None):
        status,data,_=self.call(path,body)
        assert status==200,(path,status,data)
        return data

def check_login_assets(client):
    status, _, headers = client.call('/login.css')
    assert status == 200 and headers.get_content_type() == 'text/css', (status, headers.get_content_type())

def check_public_guide(client):
    for path in ('/guide', '/guide.html'):
        status, content, headers = client.call(path)
        assert status == 200 and headers.get_content_type() == 'text/html', (path, status)
        assert '词屿家长指南'.encode() in content, (path, 'did not serve the guide')
    status, _, headers = client.call('/guide.css')
    assert status == 200 and headers.get_content_type() == 'text/css', (status, headers.get_content_type())
    assert b'href="/guide.html"' in client.ok('/login.html')
    assert client.call('/api/bootstrap')[0] == 401


def run():
    invitation=dict(line.split('=',1) for line in Path('.dev.vars').read_text().splitlines() if '=' in line)['REGISTRATION_CODE']
    a,b=Client(),Client()
    check_login_assets(a)
    check_public_guide(a)
    for path in sorted(BADGE_PATHS):
        status, image, headers = a.call(path)
        assert status == 200 and headers.get_content_type() == 'image/png', (path, status)
        assert image == Path('static' + path).read_bytes(), path
    assert a.call('/api/leaderboard')[0]==401
    assert a.call('/api/auth/me')[0]==401
    assert a.call('/api/rewards/colorful-name', {})[0]==401
    assert a.call('/api/auth/register',{},origin='https://evil.example')[0]==403
    names=['test-'+secrets.token_hex(5) for _ in range(2)]
    password='test-password-'+secrets.token_hex(10)
    for client,name in zip((a,b),names):
        status,data,h=client.call('/api/auth/register',dict(username=name,password=password,invitation=invitation))
        assert status==200,(status,data)
        assert 'HttpOnly' in h['Set-Cookie'] and 'SameSite=Strict' in h['Set-Cookie']
    first, second = a.ok('/api/auth/me'), b.ok('/api/auth/me')
    assert first['display_name'] == names[0] and second['display_name'] == names[1]
    assert a.call('/api/auth/me', {'display_name': 'x' * 25})[0] == 400
    assert a.call('/api/auth/me', {'display_name': '小岛', 'user_id': second['user_id']},
                  origin='https://evil.example')[0] == 403
    display_name = '小岛-' + names[0][-6:]
    updated = a.ok('/api/auth/me', {'display_name': '  '+display_name+'  ', 'user_id': second['user_id']})
    assert updated['user_id'] == first['user_id'] and updated['display_name'] == display_name
    assert b.ok('/api/auth/me')['display_name'] == names[1]
    tied = a.ok('/api/leaderboard')['entries']
    mine = next(row for row in tied if row['is_self'])
    other = next(row for row in b.ok('/api/leaderboard')['entries'] if row['is_self'])
    assert mine['points'] == other['points'] == 0 and mine['rank'] == other['rank']
    assert all(set(row) == {'rank', 'display_name', 'points', 'is_self', 'tier'} for row in tied)
    assert mine['tier'] is None and other['tier'] is None
    assert other['display_name'].startswith('学员 ') and names[1] not in json.dumps(tied)
    aa,bb=a.ok('/api/bootstrap'),b.ok('/api/bootstrap')
    assert len(aa['books'])==17 and aa['summary']['stars']==0
    assert aa['cloud'] and not aa['native_voice']
    assert aa['colorful_name']=={'cost':5000, 'owned':False}
    assert a.call('/api/rewards/colorful-name', {'cost':1})[0]==400
    pack=dict(id='cloud-test',title='云端测试',publisher='测试',edition='测试',grade=3,term='上',source_url='https://example.com',words=[dict(english='apple',meaning='苹果',unit='Unit 1'),dict(english='banana',meaning='香蕉',unit='Unit 1')])
    a.ok('/api/import',pack)
    assert len(a.ok('/api/bootstrap')['books'])==18
    assert len(b.ok('/api/bootstrap')['books'])==17
    assert a.call('/api/import',pack)[0]==400
    s=a.ok('/api/start',dict(book_id='cloud-test',minutes=15,learning_order='sequential'))
    sid=s['id']
    assert b.call('/api/session/'+sid)[0]==400
    assert a.call('/api/start',dict(book_id='cloud-test',minutes=15))[0]==400
    answer=dict(position=0,answer='ple',request_id='answer-one')
    result=a.ok('/api/session/'+sid+'/answer',answer)
    assert result['session']['stars']==10
    assert a.ok('/api/session/'+sid+'/answer',answer)['session']['stars']==10
    assert a.call('/api/session/'+sid+'/answer',{**answer,'answer':'bad'})[0]==400
    assert a.ok('/api/completed-words')['total']==1
    assert b.ok('/api/completed-words')['total']==0
    ranked = b.ok('/api/leaderboard')['entries']
    leader = next(row for row in ranked if row['display_name'] == display_name)
    learner = next(row for row in ranked if row['is_self'])
    assert leader['rank'] < learner['rank'] and leader['points'] == 10 and learner['points'] == 0
    assert a.ok('/api/auth/me', {'display_name': ''})['display_name'] == names[0]
    assert next(row for row in a.ok('/api/leaderboard')['entries'] if row['is_self'])['display_name'].startswith('学员 ')
    a.ok('/api/session/'+sid+'/finish',dict(position=1,request_id='finish-one'))
    assert a.ok('/api/session/'+sid+'/report')['first_correct']==1
    speech=a.ok('/api/audio/'+str(s['current']['word_id']))
    assert speech['fallback'] and speech['text']=='apple'
    cfg=a.ok('/api/rewards/config')
    a.ok('/api/rewards/config',dict(prizes=list(reversed(cfg['prizes'])),revision=cfg['revision']))
    assert a.call('/api/rewards/config',dict(prizes=cfg['prizes'],revision=cfg['revision']))[0]==400
    assert a.call('/api/rewards/draw',dict(request_id='no-money',config_revision=a.ok('/api/rewards/config')['revision']))[0]==400
    s=a.ok('/api/start',dict(book_id='cloud-test',minutes=15,learning_order='sequential',practice_type='dictation_en',dictation_mode='manual'))
    sid=s['id']
    assert s['current']['phase']=='listening'
    assert a.call('/api/session/'+sid+'/answer',dict(position=0,answer='apple',request_id='early'))[0]==400
    a.ok('/api/session/'+sid+'/ready',dict(position=0,request_id='ready'))
    for rev,value in [(2,'apple'),(1,'bad')]:
        a.ok('/api/session/'+sid+'/draft',dict(position=0,answer=value,revision=rev,request_id='draft-'+str(rev)))
    assert a.ok('/api/session/'+sid)['current']['draft']=='apple'
    a.ok('/api/session/'+sid+'/answer',dict(position=0,answer='apple',request_id='answer'))
    a.ok('/api/session/'+sid+'/next',dict(position=0,request_id='next'))
    a.ok('/api/session/'+sid+'/finish',dict(position=1,request_id='finish'))
    assert a.ok('/api/session/'+sid+'/report')['dictation_correct']==1
    lesson=a.ok('/api/phonetics')
    assert len(lesson['course'])==48 and lesson['service']['cloud'] and not lesson['service']['local']['available']
    assert a.call('/api/phonetics/config',dict(secret_id='not-a-key',secret_key='not-a-key'))[0]==400
    assert a.call('/api/phonetics/prepare',{})[0]==400
    status,body,h=a.call('/media/phonetics/lesson.mp4',headers={'Range':'bytes=0-31'})
    assert status==206 and len(body)==32,(status,len(body))
    assert not a.ok('/api/bootstrap')['active']
    saved=dict(username=names[0],password=password,summary=a.ok('/api/bootstrap')['summary'])
    Path('.wrangler/cloud-test-restart.json').write_text(json.dumps(saved))
    Path('.wrangler/cloud-test-restart.json').chmod(0o600)
    a.ok('/api/auth/logout',{})
    assert a.call('/api/bootstrap')[0]==401
    a.ok('/api/auth/login',dict(username=names[0],password=password))
    assert a.ok('/api/bootstrap')['summary']==saved['summary']
    assert Client().call('/api/auth/login',dict(username=names[0],password='wrong-password-long-enough'))[0]==401
    assert Client().call('/api/auth/login',dict(username='missing-'+secrets.token_hex(5),password=password))[0]==401
    print('PASS: authentication, CSRF, two-account isolation, catalog, learning/idempotency, dictation drafts, reports, rewards guards, audio fallback, phonetics, media Range, logout/login.')

def verify_restart():
    artifact=Path('.wrangler/cloud-test-restart.json')
    saved=json.loads(artifact.read_text())
    c=Client()
    c.ok('/api/auth/login',dict(username=saved['username'],password=saved['password']))
    assert c.ok('/api/bootstrap')['summary']==saved['summary']
    artifact.unlink()
    print('PASS: restart preserves account, learning history and summary; temporary test credentials removed.')

if __name__=='__main__':
    import sys
    verify_restart() if '--verify-restart' in sys.argv else run()
