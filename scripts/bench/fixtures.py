'''Fixed benchmark fixtures: canonical songs, service cases and parser chains.

Keep this file free of credentials. Endpoint parsing/decryption keys live in the
library sources and are used internally by the library; they must never be
printed or written into benchmark results.
'''

SOURCES = ('netease', 'qq', 'kugou', 'kuwo', 'migu', 'qianqian', 'bilibili')

# Search keyword and, when stable, the canonical song id used for by-id cases.
# migu/qianqian/bilibili derive id (and migu copyrightId) from search on every run.
SONGS = {
    'netease': {
        'keyword': '林俊杰 江南', 'id': '108914', 'free_id': '108779',
        'title': '江南', 'artist': '林俊杰', 'has_lyric': True, 'search_derived': False,
    },
    'qq': {
        'keyword': '周杰伦 晴天', 'id': '0039MnYb0qxYhV',
        'title': '晴天', 'artist': '周杰伦', 'has_lyric': True, 'search_derived': False,
    },
    'kugou': {
        'keyword': '周杰伦 晴天', 'id': 'B3A52A7A958BF0AED0EBFBA2E9A818B7',
        'title': '晴天', 'artist': '周杰伦', 'has_lyric': True, 'search_derived': False,
    },
    'kuwo': {
        'keyword': '周杰伦 晴天', 'id': '228908',
        'title': '晴天', 'artist': '周杰伦', 'has_lyric': True, 'search_derived': False,
    },
    'migu': {
        'keyword': '周杰伦 晴天', 'id': None, 'needs_copyright': True,
        'title': '晴天', 'artist': '周杰伦', 'has_lyric': True, 'search_derived': True,
    },
    'qianqian': {
        'keyword': '林俊杰 江南', 'id': None,
        'title': '江南', 'artist': '林俊杰', 'has_lyric': True, 'search_derived': True,
    },
    'bilibili': {
        'keyword': '周杰伦 晴天', 'id': None,
        'title': '晴天', 'artist': '周杰伦', 'has_lyric': False, 'search_derived': True,
    },
}

# Library sources and client classes used by the parser suite.
PARSER_CLIENTS = {
    'qq': ('musicdl.modules.sources.qq', 'QQMusicClient'),
    'kuwo': ('musicdl.modules.sources.kuwo', 'KuwoMusicClient'),
    'kugou': ('musicdl.modules.sources.kugou', 'KugouMusicClient'),
    'netease': ('musicdl.modules.sources.netease', 'NeteaseMusicClient'),
    'soda': ('musicdl.modules.sources.soda', 'SodaMusicClient'),
    'deezer': ('musicdl.modules.sources.deezer', 'DeezerMusicClient'),
    'qobuz': ('musicdl.modules.sources.qobuz', 'QobuzMusicClient'),
}

# search_result fixtures passed to parser functions (shape matches each client).
PARSER_SONGS = {
    'qq': {
        'mid': '0039MnYb0qxYhV', 'songmid': '0039MnYb0qxYhV', 'title': '晴天',
        'singer': [{'name': '周杰伦'}], 'album': {'title': '叶惠美', 'mid': '003R0iC3g2j3yS'},
        'interval': 269, 'duration': 269,
    },
    'kuwo': {
        'MUSICRID': 'MUSIC_228908', 'SONGNAME': '晴天', 'ARTIST': '周杰伦',
        'ALBUM': '叶惠美', 'DURATION': '269',
    },
    'kugou': {
        'FileHash': 'B3A52A7A958BF0AED0EBFBA2E9A818B7',
        'hash': 'B3A52A7A958BF0AED0EBFBA2E9A818B7',
        'SongName': '晴天', 'songname': '晴天', 'SingerName': '周杰伦', 'singername': '周杰伦',
        'AlbumName': '叶惠美', 'album_name': '叶惠美', 'Duration': 269, 'duration': 269,
    },
    'netease': {
        'id': '108914', 'name': '江南', 'dt': 267946,
        'ar': [{'name': '林俊杰'}], 'al': {'name': '第二天堂', 'picUrl': ''},
    },
    'soda': {'entity': {'track': {'id': '7512402632118503441'}}},
    'deezer': {'id': '142986204', 'title': 'Shape of You'},
    'qobuz': {
        'id': '37858398', 'title': 'Shape of You',
        'performer': {'name': 'Ed Sheeran'}, 'album': {'title': 'Divide', 'image': {}},
        'duration': 234,
    },
}

SKIP_INTERACTIVE = 'interactive browser verification required'
SKIP_ACCOUNT = 'requires account cookie (not configured)'

# Every _parsewith* method on the listed client classes must appear here (except
# the chain wrapper _parsewiththirdpartapis). Offline tests enforce this so an
# upstream sync cannot silently add a parser that is never measured.
# entry = (tier, method_name, skip_reason_or_None, kind)
# kind: 'parser' -> fn(search_result, request_overrides)
#       'official' -> fn(search_result) (or non-vip/vip official variants)
PARSER_CASES = {
    'qq': [
        ('l1', '_parsewithvkeysapi', None, 'parser'),
        ('l1', '_parsewithxcvtsapi', None, 'parser'),
        ('l1-truncated', '_parsewith317akapi', None, 'parser'),
        ('l1-truncated', '_parsewithxingmianapi', None, 'parser'),
        ('l2', '_parsewithchkszapi', None, 'parser'),
        ('l2', '_parsewithqqovoapi', None, 'parser'),
        ('l2', '_parsewithnkiapi', None, 'parser'),
        ('l2', '_parsewithtangapi', None, 'parser'),
        ('l2', '_parsewithhk0ccapi', None, 'parser'),
        ('l3', '_parsewithcyapi', None, 'parser'),
        ('l3', '_parsewithlzmhhhapi', None, 'parser'),
        ('l3', '_parsewithxunhuisiapi', None, 'parser'),
        ('l3', '_parsewithmikusapi', None, 'parser'),
        ('l4', '_parsewithxianyuwapi', None, 'parser'),
        ('l4', '_parsewithyutangxiaowuapi', None, 'parser'),
        ('l4', '_parsewithlxmusicapi', None, 'parser'),
        ('l4', '_parsewithlpzapi', None, 'parser'),
        ('official', '_parsewithofficialapiv1', None, 'official'),
    ],
    'kuwo': [
        ('off-chain', '_parsewithccwuapi', None, 'parser'),
        ('off-chain', '_parsewithyyy001api', None, 'parser'),
        ('off-chain', '_parsewithlxmusicapi', None, 'parser'),
        ('off-chain', '_parsewithliuyunidcapi', None, 'parser'),
        ('off-chain', '_parsewithgdstudioapi', None, 'parser'),
        ('l2', '_parsewithnxinxzapi', None, 'parser'),
        ('l2', '_parsewithhaitangwapi', None, 'parser'),
        ('l2', '_parsewithxcloudvapi', None, 'parser'),
        ('official', '_parsewithofficialapiv1', None, 'official'),
    ],
    'kugou': [
        ('l1', '_parsewithbakaapi', None, 'parser'),
        ('l2', '_parsewithqqovoapi', None, 'parser'),
        ('l2', '_parsewithlzmhhhapi', None, 'parser'),
        ('l2', '_parsewith90svipapi', None, 'parser'),
        ('l2', '_parsewithtomapi', None, 'parser'),
        ('l2', '_parsewithjbsouapi', None, 'parser'),
        ('l2', '_parsewithxianyuwapi', None, 'parser'),
        ('l3', '_parsewith317akapi', None, 'parser'),
        ('l3', '_parsewithchkszapi', None, 'parser'),
        ('l3', '_parsewithcocodownloaderapi', None, 'parser'),
        ('l3', '_parsewithhaitangwapi', None, 'parser'),
        ('official', '_parsewithofficialapiv1', None, 'official'),
    ],
    'netease': [
        ('l1', '_parsewithtmetuapi', None, 'parser'),
        ('l1', '_parsewithxuanluogeapi', None, 'parser'),
        ('l1', '_parsewithkangqiovoapi', None, 'parser'),
        ('l1', '_parsewithchkszapi', None, 'parser'),
        ('l1', '_parsewithznnuapi', None, 'parser'),
        ('l1', '_parsewithxiaoqinapi', None, 'parser'),
        ('l1', '_parsewithvincentzyu233api', None, 'parser'),
        ('l1', '_parsewithbileizhenapi', None, 'parser'),
        ('l1', '_parsewithjfjtapi', None, 'parser'),
        ('l2', '_parsewithxunjinluapi', None, 'parser'),
        ('l2', '_parsewithbugpkapi', None, 'parser'),
        ('l2', '_parsewithxingmianapi', None, 'parser'),
        ('l2', '_parsewithrrvennapi', None, 'parser'),
        ('l2', '_parsewithhaitangwapi', None, 'parser'),
        ('l2', '_parsewithguyueiapi', None, 'parser'),
        ('l2', '_parsewithcunyuapi', None, 'parser'),
        ('l3', '_parsewithnanorockyapi', None, 'parser'),
        ('l3', '_parsewithyutangxiaowuapi', None, 'parser'),
        ('l3', '_parsewithcocodownloaderapi', None, 'parser'),
        ('l3', '_parsewithffapi', None, 'parser'),
        ('l3', '_parsewithgdstudioapi', None, 'parser'),
        ('l3', '_parsewithqjqqapi', None, 'parser'),
        ('l3', '_parsewithbyfunsapi', None, 'parser'),
        ('l3', '_parsewithxiaotapi', None, 'parser'),
        ('l3', '_parsewithxcvtsapi', None, 'parser'),
        ('l3', '_parsewithxianyuwapi', None, 'parser'),
        ('l3', '_parsewithlzmhhhapi', None, 'parser'),
        ('l4', '_parsewithrxtoolapi', None, 'parser'),
        ('l4', '_parsewithceseetapi', None, 'parser'),
        ('l4', '_parsewithmanshuoapi', None, 'parser'),
        ('official', '_parsewithofficialapiv1', None, 'official'),
    ],
    'soda': [
        ('third-party', '_parsewithqiuyu520api', None, 'parser'),
        ('third-party', '_parsewithqqovoapi', None, 'parser'),
        ('official', '_parsewithofficialnonvipapiv1', None, 'official'),
        ('official', '_parsewithofficialvipapiv1', SKIP_ACCOUNT, 'official'),
    ],
    'deezer': [
        ('l1', '_parsewithdeemixerapi', None, 'parser'),
        ('l1', '_parsewithzarzapi', SKIP_INTERACTIVE, 'parser'),
        ('l2', '_parsewithdeezdownloadersapi', None, 'parser'),
        ('l2', '_parsewithmusicfabapi', None, 'parser'),
        ('off-chain', '_parsewithantrahoshiapi', None, 'parser'),
        ('off-chain', '_parsewithanandserverapi', None, 'parser'),
        ('official', '_parsewithofficialapiv1', None, 'official'),
    ],
    'qobuz': [
        ('l1', '_parsewithzarzqbzapi', SKIP_INTERACTIVE, 'parser'),
        ('l1', '_parsewithspotbyeqzzapi', SKIP_INTERACTIVE, 'parser'),
        ('l1', '_parsewithclashflacapi', None, 'parser'),
        ('l1', '_parsewithdezaltyapi', None, 'parser'),
        ('l2', '_parsewitharcodapi', SKIP_INTERACTIVE, 'parser'),
        ('l2', '_parsewithgdstudioxyzapi', None, 'parser'),
        ('l2', '_parsewithgdstudioorgapi', None, 'parser'),
        ('off-chain', '_parsewithanandserverapi', None, 'parser'),
        ('official', '_parsewithofficialapiv1', None, 'official'),
    ],
}

CHAIN_WRAPPER = '_parsewiththirdpartapis'
