"""Rank badge thresholds for the cumulative points leaderboard."""

ACE_POINTS = 10000
TIERS = (
    (1200, '热血青铜', 'bronze.png'),
    (3000, '不屈白银', 'silver.png'),
    (4500, '英勇黄金', 'gold.png'),
    (6000, '坚韧铂金', 'platinum.png'),
    (7500, '不朽星钻', 'diamond.png'),
    (9000, '荣耀皇冠', 'crown.png'),
    (ACE_POINTS, '超级王牌', 'ace.png'),
    (15000, '无敌战神', 'conqueror.png'),
)
BADGE_PREFIX = '/rank-badges/'
BADGE_PATHS = frozenset(BADGE_PREFIX + file for _, _, file in TIERS)


def tier_for_points(points):
    for minimum, name, file in reversed(TIERS):
        if points >= minimum:
            tier = {'name': name, 'badge': BADGE_PREFIX + file}
            if minimum >= ACE_POINTS:
                tier['entrance'] = True
            return tier
    return None
