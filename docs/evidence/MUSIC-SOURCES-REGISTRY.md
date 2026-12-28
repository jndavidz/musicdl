# kwqq-api 端点与凭证总册

> **状态**：现行 · **更新**：2026-12-23 · **权威性**：kwqq-api 全部出站端点与凭证的唯一权威列表
> 范围：① kwqq-api（`server/`）实际使用的端点与凭证 ② musicdl 库内置但 kwqq-api 未调用的端点 / 解析器（1.9）；**只写现状**
> 结构：一、musicdl 库内置 · 二、自行添加（自建容器 / 外网端点与凭证）
> 凭证纪律：**全文不落密钥 / Cookie / 令牌明文**，只写存放指针、符号名与当前状态；值只在 NAS / 本地 secrets，不进 git、不进聊天
> 分类判据：**库内置** = 上游 `CharlesPikachu/musicdl`（`upstream/master`）自带的源码；**自行添加** = 本仓 `server/`、`deploy/`、NAS 自建容器、我方 secrets，以及放在 `musicdl/` 目录下但上游树无此文件的 fork 新增文件
> 状态图例：✅ 现行可用 · ⚠️ 可用但受账号 / 权限限制 · ❌ 当前失效
> **状态复核工具**：`scripts/bench/`（service/media/parsers 套件）与 [SPEED-TEST-SOP.md](SPEED-TEST-SOP.md)；本文状态变更后按 SOP 记录日期与判据，不写凭证明文。

---

## 一、musicdl 库内置

kwqq-api 不直接调用库的搜索 / 下载入口，而是经 `SourceAdapter._build_client()` 构造的 `XxxMusicClient`（`musicdl/modules/sources/`）间接使用下列库端点与内置密钥。库层 fork 改动仅限缓存与链写法（不改端点）：`sources/kuwo.py` 的 `_metamemo` 缓存与显式空 tier 列表、`sources/qq.py` 的 `_metamemo` 缓存；`sources/kuwo.py` 新增的 `_parsewithliuyunidcapi` 不在链上，不被调用。

### 1.1 adapter 与库客户端映射

| 源 | 库类（`musicdl/modules/sources/`） | 调用的库入口 | 用途 |
|---|---|---|---|
| kuwo | `KuwoMusicClient`（`kuwo.py`） | `_parsewiththirdpartapis`、`_getsongmetainfo`、`KuwoMusicClientUtils`（`utils/kuwoutils.py`）、`AudioLinkTester` | 第三方链兜底、元信息、DES 加密 / 歌词解密、直链探测 |
| qq | `QQMusicClient`（`qq.py`） | `_parsewiththirdpartapis`、`_getsongmetainfo`、`QQMusicClientUtils`（`utils/qqutils.py`）、`AudioLinkTester` | 第三方链、元信息、`musicu.fcg` 签名与搜索、探测 |
| qianqian | `QianqianMusicClient`（`qianqian.py`） | `_addsignandtstoparams`、`APPID`、`AudioLinkTester` | 91q 请求签名、探测 |
| migu | `MiguMusicClient`（`migu.py`） | `_decryptresp`、`AudioLinkTester` | listen 响应 XOR 解密、探测 |
| kugou | `KugouMusicClient`（`kugou.py`） | `_getsongmetainfo`、`self.client.get` | 曲目元信息 / 搜索 session（加容器见 2.1.2） |
| netease | `NeteaseMusicClient`（`netease.py`） | 仅构造（HTTP session / tester 壳） | 解析与出链全部走 ncm-api 容器（2.1.1） |
| bilibili | `BilibiliMusicClient`（`bilibili.py`） | 仅构造（传入空 cookie 字典清空库内置 Cookie）、`AudioLinkTester` | 端点全部在 adapter（2.2） |

通用库工具：`AudioLinkTester`（`musicdl/modules/utils/misc.py`）对返回直链做 HEAD/GET 探测，无固定端点、无凭证；`SongInfo`、`cleanlrc`、`resp2json`。

### 1.2 QQ 第三方解析链（`qq.py` `_parsewiththirdpartapis`）

按顺序尝试，哪一项返回有效音频直链即停止。l1 只取前 2 项（`[:2]`）；317ak、xingmian 在 l1 列表中但被截断、不执行。**状态口径（2026-12-23 实测）**：测试曲 mid `0039MnYb0qxYhV`《晴天》，逐 parser 独立调用；整链实测 ~1s，由 l1 `vkeys` 命中。

| 层级 | parser | 端点 | 鉴权 / 密钥 | 状态（2026-12-23） |
|---|---|---|---|---|
| l1 | vkeys | `https://api.vkeys.cn/music/tencent/song/link?mid=&quality=`；配套歌词 `https://api.vkeys.cn/v2/music/tencent/lyric?mid=` | 无 | ✅ `flac` 186,980,254 B（`ws.stream.qqmusic.qq.com`，~1.3s）；链首命中 |
| l1 | xcvts | `https://api.xcvts.cn/api/music/qq?apiKey=&mid=&type=` | 内嵌 `REQUEST_KEYS` ×3（base64，`qq.py` `_parsewithxcvtsapi`） | ❌ HTTP 200 文本「接口已下架或不存在」/「请求太频繁，请稍后重试」；解析器触发 UnboundLocalError，key 无法验证 |
| l2 | chksz | `https://api.chksz.com/api/qq_music?mid=&size=master`（Referer/Origin `https://cp.chksz.top`） | 无 | ❌ 401「缺少 apikey 参数，请先登录并查看个人密钥」（接口改需 apikey，库未传） |
| l2 | qqovo | `https://qqovo.top/api/session/bootstrap` → `apiSignKey`；`https://qqovo.top/api/meting?server=tencent&type=url&id=&quality=lossless` | 运行时会话签密钥（HMAC-SHA256，`X-OM-Ts/Nonce/Sign` 头） | ❌ bootstrap HTTP 520（QQ / 酷狗 / 汽水共用） |
| l2 | nki | `https://api.nki.pw/API/music_open_api.php?mid=&apikey=` | 内嵌 `REQUEST_KEYS` ×2（base64，`_parsewithnkiapi`） | ❌ HTTP 502 Bad Gateway（key 真伪不可验证） |
| l2 | tang | `https://tang.api.s01s.cn/music_open_api.php?mid=` | 无 | ❌ ConnectTimeout（10s） |
| l2 | hk0cc | `https://api.hk0.cc/api/qqmusic?mid=` | 无 | ❌ HTTP 200 元数据正常，但 `song_play_url*` 全空（无直链） |
| l3 | cy | `https://cyapi.top/API/qq_music.php?apikey=&type=json&mid=&quality=lossless` | 内嵌 `REQUEST_KEYS` ×2（hex，`_parsewithcyapi`） | ✅ `mp3` 320k 10,792,943 B（`isure6.stream.qqmusic.qq.com`）；2/2 key 有效（无效 key → 403） |
| l3 | lzmhhh | `https://music.lzmhhh.com/api/music/url`（POST `id=&type=qq`） | 无 | ❌ 401 `{"code":-1,"error":"NEED_PASS"}` |
| l3 | xunhuisi | `https://api.xunhuisi.store/API/QQMusic/Song.php?mid=&type=json` | 无 | ✅ `m4a`（AAC 192k）6,519,764 B；间歇（一次读超时，重试 3/3 成功） |
| l3 | mikus | `https://meting.mikus.ink/api?server=tencent&type=url&id=` | 无 | ❌ DNS 解析失败 |
| l4 | xianyuw | `https://apii.xianyuw.cn/api/v1/qq-music-search?id=&key=&no_url=0&br=hires` | 内嵌 `REQUEST_KEYS` ×2（base64，`_parsewithxianyuwapi`） | ❌ 403「账号已被封禁」（2/2 key 被识别；无效 key → 401） |
| l4 | yutangxiaowu | `https://api.yutangxiaowu.cn/api/v1/qqmusic/music?songmid=` | 无 | ❌ HTTP 200 但 `url:null`（仅元数据） |
| l4 | lxmusic | `https://lxmusicapi.onrender.com/url/tx/{mid}/{quality}`（header `X-Request-Key: share-v3`，非密钥） | 无 | ❌ ReadTimeout（10s） |
| l4 | lpz | `https://lpz.chatc.vip/apiqq.php?songmid=&type=json&br=1` | 无 | ❌ 404 Not Found（直连另见 TLS 证书异常） |

库内置官方路径 `_parsewithofficialapiv1`（匿名 `Credential()`，GetEVkey/GetVkey）❌ 无有效直链（匿名无 purl）；`QQMusicClientUtils` 匿名 `musicu.fcg`（搜索 / 元信息 / 歌词 / 评论 / 浏览）✅（见 1.7）。

### 1.3 酷我第三方解析链与内置工具（`kuwo.py` / `utils/kuwoutils.py`）

链只启用 l2 三项（l1 / l3 为空）。**状态口径（2026-12-23 实测）**：测试曲 rid `228908`《晴天》；整链 ~0.9s 由 l2 `nxinxz` 命中。

| 层级 | parser | 端点 | 鉴权 | 状态（2026-12-23） |
|---|---|---|---|---|
| l2 | nxinxz | `http://music.nxinxz.com/kw.php?id=&level=&type=json` | 无 | ✅ `flac` 55,397,039 B（`car-er.kuwo.cn`，~3.3s） |
| l2 | haitangw | `https://musicapi.haitangw.net/music/kw.php?id=&level=&type=json` | 无 | ⚠️ 间歇：首测 ✅ `flac` 55,397,039 B（0.5s）；后续 3 次直连 Connect/Read timeout |
| l2 | xcloudv | `https://music.xcloudv.top/php/kuwo_backup_source.php`（POST `action=url&songid=&yz=5`） | 无 | ❌ 404 Not Found（返回站点 HTML） |

adapter 直接复用的库内置工具（对应出站点见 2.2）：

| 库入口 | 内置密钥符号（值不落本文） | 用途 | 状态（2026-12-23） |
|---|---|---|---|
| `KuwoMusicClientUtils.encryptquery` | `SECRET_KEY_SONG`（`utils/kuwoutils.py`） | DES 加密 `mobi.kuwo.cn/mobi.s?f=kuwo&q=` 的 `q` | ✅ 实测 `mobi.s` 200 且返回 `url` |
| `KuwoMusicClientUtils.buildlyricsparams` / `decodelyrics` / `convertrawlrc` | `SECRET_KEY_LYRIC`（同上） | 酷我歌词请求参数与响应解密 | ✅ 现行（adapter 日常调用，见 2.2 歌词端点） |
| `_getsongmetainfo`（本地实例 memo） | — | `https://m.kuwo.cn/newh5/singles/songinfoandlrc`；兜底 `https://www.kuwo.cn/play_detail/{id}` | ✅ 正常返回元信息 |

库内置官方 `_parsewithofficialapiv1`（无 Cookie）✅ `flac` 55,397,039 B（0.4s）。

### 1.4 千千 91q 签名（`qianqian.py`）

`QianqianMusicClient.APPID` 与 `_addsignandtstoparams(secret=...)`：`_addsignandtstoparams` 只追加 `timestamp` 与 `sign = md5(按键名排序的 k=v 串 + secret)`；`appid` 由调用方传入（`_constructsearchurls` 与 adapter 的做法，缺 `appid` 服务端回 `errno 22001 缺少appid参数`）。密钥为上游内置符号，不写值。**状态（2026-12-23）**：✅ 带 `appid` 的签名请求 `v1/search` 返回 200 `state:true`、结果正常。

### 1.5 咪咕响应解密（`migu.py`）

`MiguMusicClient.MIGU_KEY` 与 `MAGIC`：adapter 通过 `self.client._decryptresp` 与 `server/adapters/migu.py` 的 `resp2json_migu` 解密 listen / 歌词响应。密钥为上游内置符号，不写值。**状态（2026-12-23）**：✅ 现行（adapter listen 响应解密正常；`search_all.do` 匿名 200）。

### 1.6 酷狗元信息（`kugou.py` `_getsongmetainfo`）

`https://m.kugou.com/app/i/getSongInfo.php?cmd=playInfo&hash=` 与 `http://mobilecdnbj.kugou.com/api/v3/album/info?albumid=&version=9108&plat=0`；匿名。adapter 仅 `song_info` 使用。**状态（2026-12-23）**：✅ 正常返回曲目元信息（解析链实测多次调用均成功）。

### 1.7 QQ 官方端点与签名工具（`utils/qqutils.py`）

| 项 | 内容 |
|---|---|
| 端点 | `QQMusicClientUtils.endpoint` = `https://u.y.qq.com/cgi-bin/musicu.fcg` |
| 签名 / 身份 | `buildrequestdata`、`randomsearchid`、`SearchType`、`Credential()`（匿名，无登录 Cookie） |
| adapter 调用场景 | 搜索（`_search_raw`）、逐字歌词（`PlayLyricInfo/GetPlayLyricInfo`，`qrc:1`）、评论（`music.globalComment.CommentRead/GetHotCommentList`）、浏览（专辑 / 歌单 / 歌手 / 分类，`server/adapters/qq.py`） |
| 元信息 | `QQMusicClient._getsongmetainfo` → 同端点，module `music.pf_song_detail_svr` / `get_song_detail_yqq` |
| 状态（2026-12-23） | ✅ 匿名可用（adapter 日常调用；`_getsongmetainfo` 实测正常返回） |

### 1.8 库内置密钥 / 协议常量登记（仅指针，含状态）

**状态（2026-12-23 实测）**：仅列符号与指针，不含值；`❓` 表示端点故障导致 key 真伪无法区分。

| 凭证 / 常量 | 符号与文件 | 使用方 | 状态（2026-12-23） |
|---|---|---|---|
| 网易账户 Cookie（`MUSIC_U`） | `musicdl/modules/utils/neteaseutils.py` `DEFAULT_COOKIES` | 网易库官方路径 / 第三方链默认 cookie | ❌ 已失效（详见 1.9.3） |
| 网易第三方请求密钥 | `musicdl/modules/sources/netease.py` 各 parser `REQUEST_KEYS` | 网易库链 | 见 1.9.3（bileizhen 2/2 ✅；xianyuw 封禁；xcvts 失败；xunjinlu/xingmian/cunyu 不可验证） |
| QQ 第三方请求密钥 | `musicdl/modules/sources/qq.py` 各 parser `REQUEST_KEYS` | QQ 链 | xcvts ×3 ❓ 限流/接口下架；nki ×2 ❓ 502；cy ×2 ✅；xianyuw ×2 ⚠️ 封禁；xingmian ×1 ❓ 404；317ak ×2 ❓ 403 |
| 酷我第三方请求密钥 | `musicdl/modules/sources/kuwo.py` `_parsewithyyy001api` `REQUEST_KEYS` ×3 | 酷我链外 | ❓ DNS 失败不可验证 |
| 酷我 ccwu 内置 Cookie | `kuwo.py` `_parsewithccwuapi` 内嵌 anubis JWT | 酷我链外 | ❌ 已过期（`exp` 2026-09-08）且端点连接重置 |
| 酷我 liuyunidc RC4 密钥 | `kuwo.py` `_parsewithliuyunidcapi` `RC4_KEY` | 酷我链外（fork 新增） | ❓ 函数缺 `json` 导入触发 NameError，未发请求 |
| 酷狗第三方请求密钥 | `musicdl/modules/sources/kugou.py` 各 parser `REQUEST_KEYS` | 酷狗链 | xianyuw ×2 ⚠️ 封禁；317ak ×3 ❓ 403 |
| 酷我接口 / 歌词密钥 | `musicdl/modules/utils/kuwoutils.py` `SECRET_KEY_SONG`、`SECRET_KEY_LYRIC` | 加密请求与歌词解密 | ✅ 现行（1.3） |
| 千千 appid + 签名 secret | `qianqian.py` `APPID`、`_addsignandtstoparams` 默认 `secret` | 千千全部请求 | ✅ 现行（1.4） |
| 咪咕响应密钥 | `migu.py` `MIGU_KEY`、`MAGIC` | 咪咕 listen / 歌词解密 | ✅ 现行（1.5） |
| QQovo 会话签密钥 | 运行时 `https://qqovo.top/api/session/bootstrap` 返回 `apiSignKey` | QQ / 酷狗 / 汽水链 | ❌ bootstrap HTTP 520，不可得 |
| Deezer antra 账户池 | `sources/deezer.py` `_parsewithantrahoshiapi` 内置 base64 账号 ×10 | Deezer 链外 | ❌ `POST /api/auth/login` 401 `Invalid username or password` |
| Qobuz arcod 账户池 | `sources/qobuz.py` `_parsewitharcodapi` 内置 base64 账号 ×3 | Qobuz 链外（l2） | ❌ 站点 `/api/auth/check-migrated` 404（登录流程失败） |
| anandserver `X-API-Key` | `sources/deezer.py` / `sources/qobuz.py` `_parsewithanandserverapi` | 两源链外 | ❌ `qobuz` 403；`deezer` 连接重置（内置 key 不可用） |
| 酷狗官方账户 Cookie（库侧） | 无内置；需调用方传 `default_parse_cookies` | 酷狗官方 `_parsewithofficialapiv1` | 无 Cookie 时 ❌（0.4s 无有效结果） |
| QQ / 网易官方匿名签名工具 | `QQMusicClientUtils` / `NeteaseMusicClient` `EapiCryptoUtils` | adapter 官方请求 | ✅ 现行（1.7；EAPI 仅免费曲出链） |
| Weapi 协议常量 | `neteaseutils.py` `WeapiCryptoUtils` | 网易库 | 仅定义，库链路未调用 |

> 放在 `musicdl/modules/utils/lyricfmt.py` 里的逐字歌词解密常量属于 fork 新增文件，见 2.4。

### 1.9 musicdl 库内置但 kwqq-api 未调用

以下均为上游库层现存代码（`upstream/master`），kwqq-api 七源 adapter **不调用**；仅登记端点、调用方式与密钥符号指针（值不落本文）。

#### 1.9.1 QQ：链内被截断未执行的 parser

`musicdl/modules/sources/qq.py` `_parsewiththirdpartapis` 的 l1 列表取前 2 项（vkeys、xcvts），以下两项在列表中但不执行。**状态（2026-12-23 实测）**：

| parser | 端点 | 内嵌密钥指针 | 状态（2026-12-23） |
|---|---|---|---|
| `_parsewith317akapi` | `https://api.317ak.com/api/yinyue/qqyinyue?ckey=&i=&br=&type=json&lrc=1` | `qq.py` `REQUEST_KEYS`（2 把 base64） | ❌ 403 nginx（2/2 key 与无效 key 同为 403，WAF 层，key 不可验证） |
| `_parsewithxingmianapi` | `https://api.xingmian.bbroot.com/API/qqmusicparse.php?id=&apikey=&quality=` | `qq.py` `REQUEST_KEYS`（1 把 base64） | ❌ 404 nginx（key 不可验证） |

#### 1.9.2 酷我：库链外 parser

`musicdl/modules/sources/kuwo.py` `_parsewiththirdpartapis` 只启用 l2 三项（见 1.3），以下 parser 在库中存在但不在链上。**状态（2026-12-23 实测）**：

| parser | 端点 / 请求 | 备注 | 状态（2026-12-23） |
|---|---|---|---|
| `_parsewithccwuapi` | `http://kw.006lp.ccwu.cc:7119/api/song?id=&level=lossless&stream=0` | 内置 anubis Cookie（已过期）；l1 禁用 | ❌ ConnectionResetError（直连被重置） |
| `_parsewithyyy001api` | `https://apione.apibyte.cn/kwmusic?key=&action=music_url&music_id=&quality=` | `REQUEST_KEYS` 3 把 base64；l3 禁用 | ❌ DNS 解析失败（`apione.apibyte.cn` 不解析；key 不可验证） |
| `_parsewithlxmusicapi` | `https://lxmusicapi.onrender.com/url/kw/{id}/flac`（header `X-Request-Key: share-v3`） | l3 禁用 | ❌ ReadTimeout（10s） |
| `_parsewithliuyunidcapi` | `https://kwdec.liuyunidc.cn/kwurl`（RC4，`RC4_KEY` 内嵌） | fork 新增函数，未入链 | ❌ 函数触发 NameError（`kuwo.py` 未导入 `json`，代码缺陷，未发请求） |
| `_parsewithgdstudioapi` | `https://music-api.gdstudio.xyz/api.php?types=url&id=&source=kuwo&br=999` | l3 禁用 | ❌ HTTP 400 `{"detail":"Value of \`source\` is not supported."}` |

#### 1.9.3 网易：库内置解析链与内置凭证

**整体状态（2026-12-23 实测，只读）**：全链 30 个 parser 仅 **4 个有效**（`bileizhen`、`jfjt`、`gdstudio`、`byfuns`）；整链可出链，但前序死节点超时导致耗时 23–36s，实际由 l1 `bileizhen` 命中（先于 `jfjt`）。库层 `_parsewiththirdpartapis` 在带自定义 cookie（非内置 `DEFAULT_COOKIES`）时整链短路；kwqq-api 不走此链。以下状态以测试曲 108914《江南》（fee=1）逐 parser 独立调用为准；免费曲 108779（fee=8）用于官方 EAPI 对照。

| 层 | parser | 端点 | 鉴权 / 密钥指针 | 状态（2026-12-23） |
|---|---|---|---|---|
| l1 | `tmetu` | `https://music.tmetu.cn/api/?miss=songAll&id=&level=&withLyric=true` | 无 | ❌ DNS 解析失败 |
| l1 | `xuanluoge` | `https://music.qinglvai.top/api/index.php`（`route=/music/detail`、`/music/lyric`） | 无 | ❌ 404（路由不可用） |
| l1 | `kangqiovo` | `https://ncm.kangqiovo.com/Song_V1`（POST `url=&level=&type=json`） | 无 | ❌ 读超时（10s） |
| l1 | `chksz` | `https://api.chksz.com/api/163_music?id=&level=` | 无 | ❌ 401 Unauthorized |
| l1 | `znnu` | `https://music.znnu.com/api/key` → `/api/song`（POST，`X-Key-Token` + HMAC 签名 + AES-GCM 响应） | `HMAC_SECRET_KEY` 内嵌 `netease.py` | ❌ DNS 解析失败（签名密钥无法验证） |
| l1 | `xiaoqin` | `https://nextmusic.toubiec.cn/api/ip` → `/api/getSongUrl` / `getMusicUrl` / `getSongInfo` / `getSongLyric`（POST） | 无 | ❌ DNS 解析失败 |
| l1 | `vincentzyu233` | `http://xwl.vincentzyu233.cn:51217/v2/music/netease?id=&quality=9` | 无 | ❌ 连接超时（10s） |
| l1 | `bileizhen` | `https://api.bileizhen.top/api/netease?id=&level=`（`X-Api-Key`） | `REQUEST_KEYS` 2 把 base64 | ✅ `flac` / `jymaster` 173,031,298 B（`m801.music.126.net`）；2/2 key 有效 |
| l1 | `jfjt` | `https://dm.jfjt.cc/Song_V1`（POST `url=&level=&type=json`） | 无 | ✅ `flac` / `jymaster` 173,031,298 B（`m801.music.126.net`） |
| l2 | `xunjinlu` | `https://api.xunjinlu.fun/apis/wymusic?action=song&id=&key=&level=` | `REQUEST_KEYS` 2 把 base64 | ❌ 502「Failed to obtain server IP from upstream」（2/2 key 同错，真伪不可区分） |
| l2 | `bugpk` | `https://api.bugpk.com/api/163_music?ids=&level=&type=json` | 无 | ❌ 读超时（10s） |
| l2 | `xingmian` | `https://api.xingmian.bbroot.com/API/netease_music_api.php?id=&quality=&apikey=` | `REQUEST_KEYS` 1 把 base64 | ❌ 404（nginx；key 无法验证） |
| l2 | `rrvenn` | `https://music.rrvenn.cn/Song_V1`（POST） | 无 | ❌ DNS 解析失败 |
| l2 | `haitangw` | `https://musicapi.haitangw.net/music/wy.php?id=&level=&type=json` | 无 | ❌ 连接超时（10s） |
| l2 | `guyuei` | `https://www.guyuei.com/music/163.php?url=&yinzhi=hns` | 无 | ❌ 403 Forbidden |
| l2 | `cunyu` | `https://www.cunyuapi.top/163music_play?id=&quality=&api_token=` | `REQUEST_KEYS` 1 把 base64 | ❌ DNS 解析失败（key 无法验证） |
| l3 | `nanorocky` | `https://metingapi.nanorocky.top/?server=netease&type=url&id=&br=2000` | 无 | ❌ 418 反爬页（无可用直链） |
| l3 | `yutangxiaowu` | `https://api.yutangxiaowu.cn/api/music/Song_V1?url=&level=&type=json` | 无 | ❌ 500 Internal Server Error |
| l3 | `cocodownloader` | `https://cocodownloader.markqq.com/api/url?id=&provider=netease&quality=jymaster` | 无 | ❌ 返回 HTML 首页（无直链） |
| l3 | `ffapi` | `https://ffapi.cn/int/v1/netease_url?id=&quality=` | 无 | ❌ 连接被重置（Connection reset） |
| l3 | `gdstudio` | `https://music-api.gdstudio.xyz/api.php?types=url&id=&source=netease&br=999` | 无 | ✅ `flac` / `hires` 31,646,511 B（`m8.music.126.net`） |
| l3 | `qjqq` | `https://metings.qjqq.cn/Song_V1`（POST） | 无 | ❌ 上游响应 `data.url=null`（仅元数据/歌词；触发 UnboundLocalError） |
| l3 | `byfuns` | `https://api.byfuns.top/1/?id=&level=hires` | 无 | ✅ `flac` / `hires` 31,646,511 B（`m7.music.126.net`） |
| l3 | `xiaot` | `https://api.s0o1.com/API/wyy_music/?id=&yz=7` | 无 | ❌ 上游业务 500（`status:500`，上游连 127.0.0.1:5000 失败） |
| l3 | `xcvts` | `https://api.xcvts.cn/api/music/163music?apiKey=&id=&br=999000` | `REQUEST_KEYS` 2 把 base64 | ❌ 2/2 key 被识别但返回 `code:-1 解析失败`（无效 key 回「无效密钥」） |
| l3 | `xianyuw` | `https://apii.xianyuw.cn/api/v1/163-music-search?id=&key=&no_url=0&br=hires` | `REQUEST_KEYS` 1 把 base64 | ❌ 403「账号已被封禁」（key 被识别；无效 key 回 401） |
| l3 | `lzmhhh` | `https://music.lzmhhh.com/api/music/url`（POST `id=&type=wy`） | 无 | ❌ 401 Unauthorized |
| l4 | `rxtool` | `https://api.rxtool.top/api/meteasecloudmusic.php?id=&level=hires` | 无 | ❌ 403 Forbidden |
| l4 | `ceseet` | `https://m-api.ceseet.me/url/wy/{id}/hires` | 无 | ❌ 读超时（10s） |
| l4 | `manshuo` | `https://api.manshuo.ink/wyy/Download`（POST `id=&quality=`） | 无 | ❌ DNS 解析失败 |

**库内置网易凭证 / 常量状态（2026-12-23 实测，仅指针，不写值）**

| 凭证 / 常量 | 符号与文件 | 状态 |
|---|---|---|
| 网易账户 Cookie（`MUSIC_U`） | `musicdl/modules/utils/neteaseutils.py` `DEFAULT_COOKIES`（`NeteaseMusicClient` 默认写入 search/parse/download cookie） | ❌ **已失效**：`/api/nuser/account/get` 带与不带均 `code=200`、`account=null`；官方 EAPI 免费曲（108779，fee=8）匿名即可得 128k/320k，VIP 曲（108914，fee=1）各档 `url:null`；`_parsewithofficialapiv1` 对 108914 / 186016 均 `valid=False` |
| bileizhen 请求密钥 ×2 | `musicdl/modules/sources/netease.py` `_parsewithbileizhenapi` `REQUEST_KEYS` | ✅ 2/2 有效（无效 key 返回 401「API Key 无效」） |
| xianyuw 请求密钥 ×1 | 同上 `_parsewithxianyuwapi` | ⚠️ key 被识别但账号封禁（403） |
| xcvts 请求密钥 ×2 | 同上 `_parsewithxcvtsapi` | ⚠️ 2/2 key 被识别，服务端解析失败 |
| xunjinlu 请求密钥 ×2 | 同上 `_parsewithxunjinluapi` | ⚠️ 2/2 均 502 上游取 IP 失败，key 真伪不可区分 |
| xingmian 请求密钥 ×1 | 同上 `_parsewithxingmianapi` | ❓ 端点 404，无法验证 |
| cunyu 请求密钥 ×1 | 同上 `_parsewithcunyuapi` | ❓ DNS 失败，无法验证 |
| znnu HMAC 签名密钥 | 同上 `_parsewithznnuapi` `HMAC_SECRET_KEY` | ❓ DNS 失败，无法验证 |
| EAPI / Weapi 协议常量 | `musicdl/modules/utils/neteaseutils.py` `EapiCryptoUtils` / `WeapiCryptoUtils` | 协议常量（非账户凭证）；EAPI 加密工作正常（官方免费曲已验通）；Weapi 常量在网易客户端流程中未调用 |

**库内置官方端点（可达，但受凭证失效限制）**：`POST https://music.163.com/api/cloudsearch/pc`（搜索）、`POST https://interface3.music.163.com/api/v3/song/detail`、`POST https://interface3.music.163.com/api/song/lyric`、`POST https://music.163.com/api/v6/playlist/detail`、`POST https://interface3.music.163.com/eapi/song/enhance/player/url/v1` 均返回 200；EAPI 仅免费曲可出链，VIP 曲需有效 Cookie。

#### 1.9.4 酷狗：库内置解析链与官方端点

`musicdl/modules/sources/kugou.py` `_parsewiththirdpartapis` 全链（kwqq-api 走 kugou-api 容器，不走此链）。**状态口径（2026-12-23 实测）**：测试曲 FileHash `B3A52A7A958BF0AED0EBFBA2E9A818B7`《晴天》；逐 parser 独立调用，整链实测 **71.3s、全部失败**。

| 层 | parser | 端点 | 鉴权 / 密钥指针 | 状态（2026-12-23） |
|---|---|---|---|---|
| l1 | `baka` | `https://api.baka.plus/meting/?server=kugou&type=url&id={hash}&br=2000` | 无 | ❌ HTTP 503 `Temporarily unavailable`（返回 24B 文本/非音频） |
| l2 | `qqovo` | `https://qqovo.top/api/session/bootstrap` → `https://qqovo.top/api/meting?server=kugou&type=url&id={hash}&quality=lossless` | 会话签密钥（HMAC-SHA256） | ❌ bootstrap HTTP 520 |
| l2 | `lzmhhh` | `https://music.lzmhhh.com/api/music/url`（POST `id={hash}&type=kg`） | 无 | ❌ 401 `NEED_PASS` |
| l2 | `90svip` | `https://music.90svip.cn/`（POST `input={hash}&filter=id&type=kugou&page=1`） | 无 | ❌ DNS 解析失败 |
| l2 | `tom` | `https://music.tom.moe/`（POST 同 90svip） | 无 | ❌ HTTP 405 Not Allowed（openresty） |
| l2 | `jbsou` | `https://www.jbsou.cn/`（先 GET 首页取 `mk_visit` cookie 再搜） | 会话 cookie | ❌ 首页返回「加载中…」反爬页（476B，无 `mk_visit` cookie） |
| l2 | `xianyuw` | `https://apii.xianyuw.cn/api/v1/kugou-music-search?id={hash}&key=&no_url=0&br=hires` | `REQUEST_KEYS` 2 把 base64 | ❌ 403「账号已被封禁」（2/2 key 被识别；无效 key → 401） |
| l3 | `317ak` | `https://api.317ak.com/api/yinyue/kugougl?ckey=&i=&br=&type=json&lrc=1` | `REQUEST_KEYS` 3 把 base64 | ❌ 403 nginx（3/3 key 与无效 key 同为 403，不可验证） |
| l3 | `chksz` | `https://api.chksz.com/api/kugou_music?id={hash}&size=master` | 无 | ❌ 401 Unauthorized |
| l3 | `cocodownloader` | `https://cocodownloader.markqq.com/api/url?id={hash}&provider=kugou` | 无 | ❌ HTTP 200 返回站点 HTML 首页（无直链） |
| l3 | `haitangw` | `https://musicapi.haitangw.net/kgqq/kg.php?type=json&id={hash}&level=`；备 `https://music.haitangw.cc/kgqq/kg.php` | 无 | ❌ 读/连接超时；无直链时解析器触发 UnboundLocalError（代码缺陷） |

库内置官方通道（kwqq-api 不使用）：`_parsewithofficialapiv1` / `KugouMusicClientUtils.getsongurl` 官方 `/v5/url`（无 Cookie 实测 ❌ 0.4s 无有效结果；蝰蛇档需超级 VIP）；歌词 `https://krcs.kugou.com/search` → `https://lyrics.kugou.com/download`（`ver=1&man=yes&client=mobi`）。

#### 1.9.5 其他库内置源（kwqq-api 不调用）

**状态（2026-12-23 实测）**：

| 源（库文件） | 端点 / 通道 | 解析链 / 官方状态 |
|---|---|---|
| 汽水（`sources/soda.py`） | 搜索 `https://api.qishui.com/luna/search/track?`；官方 VIP `https://api.qishui.com/luna/pc/track_v2?`、`.../luna/pc/playlist/detail?`；分享页元信息/试听/歌词 `https://music.douyin.com/qishui/share/track?track_id=`；第三方 `https://qiuyu520.fun/qishuiParse/api/track_v2`（POST AES-256-GCM 载荷）、QQovo `server=qishui` | 第三方链 ❌（qiuyu520 404；qqovo bootstrap 520；整链 3.8s 失败）；官方非 VIP `_parsewithofficialnonvipapiv1` ✅ 分享页试听 `m4a` 972,262 B（~2.3s）；官方 VIP 路径需登录 Cookie（库无内置账户，未配置不可用） |
| Deezer（`sources/deezer.py`） | 搜索 `https://api.deezer.com/search/track?`；元信息 `http://www.deezer.com/ajax/gw-light.php`（`deezer.getUserData` / `song.getData`）、`https://api.deezer.com/track/{id}`；官方出链 `https://media.deezer.com/v1/get_url`；歌词 `https://pipe.deezer.com/api`；歌单 `.../gw-light.php?method=deezer.pagePlaylist` / `https://api.deezer.com/playlist/{id}`；第三方链 `deemixer.com/process`、`musicfab.io/api/deezer`、`deezdownloaders.com/api/track.php` + `/api/downloader.php`、`antra.hoshi.cfd/api/{auth/login,resolve,jobs}`、`deezer.anandserver.cfd/api/stream/{id}` | 第三方链 = deemixer · zarz · deezdownloaders · musicfab：l1 deemixer ✅ `flac` 27,450,965 B（~12s，整链命中）；l1 zarz ❌ 需浏览器交互验证（Turnstile challenge，无有效会话，会等待 300s）；l2 deezdownloaders ❌ `KeyError: 'name'`（200 空 HTML）；l2 musicfab ❌ 502 `upstream_unavailable (http_403)`；链外 antra ❌ 401（内置账号池失效）；anandserver ❌ 连接重置/403。官方无账号 `_parsewithofficialapiv1` ✅ 仅 preview `mp3` 479,827 B（30s 试听） |
| Qobuz（`sources/qobuz.py`） | 搜索 `https://www.qobuz.com/api.json/0.2/catalog/search?`；歌单 `https://www.qobuz.com/api.json/0.2/playlist/get?`；第三方链 `zarzqbz`、`https://verify.spotbye.qzz.io`（社区鉴权）、`https://clashflac.kanjijewels.com/api/qobuz/resolve` + `/download`、`https://api.dezalty.com/auth/telegram/guest` + `/download/qobuz/stream`、`arcod.xyz`、`https://music.gdstudio.xyz/api.php` / `.org` | 第三方链 l1：zarzqbz ❌ 需浏览器交互验证（`api.zarz.moe` challenge/Turnstile，无会话）；spotbyeqzz ❌ 验证服务 `/bootstrap` 返回 HTML（非 JSON），社区会话无法建立；clashflac ❌ 404 Not Found（另见直连超时）；dezalty ⚠️ 可取 guest token，`/download/qobuz/stream` 200 返回 `data.url`，但耗时 >10s 触发库超时（解析器 ❌），`quality_str=Normal` 有损。l2：arcod ❌ 站点 `/api/auth/check-migrated` 404（内置 3 账户不可用）；gdstudioxyz ❌ SSL EOF/连接重置；gdstudioorg ❌ 403/超时；链外 anandserver ❌ 403（内置 key 无效）；官方无 token ❌ 无结果（7.1s）。**链首 zarzqbz 在无交互环境下会阻塞等待 300s** |
| Apple Music（`sources/apple.py`、`utils/appleutils.py`） | `https://amp-api.music.apple.com/v1/catalog/{storefront}/search`、`/songs/{id}`、`/albums/{id}`、`/playlists/{id}`、`/artists/{id}`、`/v1/me/account`；`https://play.itunes.apple.com/WebObjects/MZPlay.woa/wa/webPlayback` + `acquireWebPlaybackLicense`；`https://itunes.apple.com/lookup`；wrapper `http://127.0.0.1:30020/`（解密 `127.0.0.1:10020`） | 无第三方解析链；无 `media-user-token` 且未启 wrapper 时仅 preview（未复测） |
| 网页源（`modules/thirdpartysites/`） | `buguyy.top/api/{search,getdown,geturl}`、`www.fangpiw.com/s/{kw}` + `POST /member/common-play-url`（form `id,purpose=play`）、`www.5song.xyz/search.html` + `POST /play/songdown.php`（夸克）+ `/play/lrc.php`、`www.gequbao.com/s/{kw}` + `POST /member/common-play-url`、`www.gequhai.com/s/{kw}` + `POST /api/music`、`www.gequke.com/search?s=` + `POST /api/music`、`www.163cn.cc/search.html?` + `/download/{id}.html?t=0\|1`（夸克）、`www.htqyy.com/home/search?wd=`、`www.kkws.cc/search.html?key=` + `/getdown`、`music.leedodo.com` + `POST /wp-admin/admin-ajax.php`、`www.mgmp3.top/api/{search,getdown,geturl}`、`api.qqmp3.vip/api/{songs,kw}.php`、`www.sgogo.com/src/{kw}`（夸克）、`www.2t58.com/so/{kw}.html` + `/plug/down.php`、`xiageba.liumingye.cn/api/music/search?` + `so.liumingye.cn/api/music/{id}`、`www.xmfwav.com/allsrc/{kw}`、`1mp3.top/search.html?keyword=` + `/geturl`、`yinyueku.cn/api.php` | 无解析链 / 无内置凭证（均只经 `MusicClientBuilder` 库直用）；本次未逐站复测；`heishan` 需 `quark_parser_config.cookies` 否则 `assert`，`gequke` 无 cookie 仅能下 MP3 |
| 通用类（`modules/common/`） | gdstudio `music.gdstudio.xyz\|org/api.php` + `/time`；jbsou `www.jbsou.cn/`（`mk_visit`）；mp3juice `mp3juice.sc` 动态 apiKey + `theta.thetacloud.org/api/v1/{auth,init}`；tunehub `tunehub.sayqz.com/api/v1/{methods/*/search,parse}` + `api.yexin.de5.net/api/tunehub/parse` + `api.qijieya.cn/meting/`；myfreemp3 `www.myfreemp3.com.cn`；xiaobai | 无解析链 / 无内置凭证（仅库直用）；本次未逐站复测 |

库内其他内置凭证 / 账户池（kwqq-api 不涉及）：Deezer `arl` / Qobuz `x-user-auth-token` 需自配；`musicdl` 内置免费账户池（antrahoshi 等，见 `sources/deezer.py` / `sources/qobuz.py`；实测失效）；TuneHub `REQUEST_API_KEYS`；YouTube `REPAIDAPI_KEYS` / `DEFAULT_API_KEY`；TIDAL `CANDIDATED_CLIENT_ID_SECRETS`（`utils/tidalutils.py`）——本次仅核验与解析链相关的账户池（见 1.8），其余未测。

---

## 二、自行添加

### 2.1 自建容器

| 容器 | 地址 | 角色 | 代码入口 |
|---|---|---|---|
| ncm-api | `http://10.10.10.2:3000`（`NCM_API_BASE`） | 网易云曲库 / 出链 / 歌词 / MV / 透传（NeteaseCloudMusicApiEnhanced） | `server/adapters/netease.py`、`server/proxy.py` |
| kugou-api | `http://10.10.10.2:3001`（`KUGOU_API_BASE`） | 酷狗曲库 / 出链 / 评论 / MV / 透传（KuGouMusicApi） | `server/adapters/kugou.py`、`server/proxy.py` |
| cookie-server | `http://10.10.10.2:3002/kugou` | 酷狗概念版 cookie 刷新 / 分发（`kugou_refresh.sh`）；kwqq-api 进程自身读挂载的 `kugou_token.json`，不直连本服务 | NAS 侧部署 |
| musicdl-api | `:3003`（`KWQQ_PORT`） | kwqq-api 本体（FastAPI） | `server/app.py` |
| musicdl-webgui | `:3004`（按需拉起） | 下载界面，回环调 `127.0.0.1:3003` | `examples/musicdlwebgui/` |

#### 2.1.1 ncm-api 端点

| 端点 | 用途 |
|---|---|
| `/cloudsearch` | 搜索；专辑 / 歌单 / MV 检索（`type=10/1000/1004`） |
| `/song/url/v1?level=` | 出链 |
| `/song/detail`、`/album`、`/playlist/track/all`、`/playlist/detail`、`/search` | 元信息 / 专辑 / 歌单 / 歌词关联检索 |
| `/lyric`、`/lyric/new` | 行级歌词 / 逐字歌词（`yrc`） |
| `/mv/detail`、`/mv/url` | MV 详情与直链 |
| `/comment/music` | 评论 |
| `/toplist`、`/playlist/hot`、`/playlist/catlist`、`/top/playlist`、`/artists`、`/artist/songs`、`/artist/album` | 浏览：榜单 / 歌单标签与推荐 / 歌手 |
| `/netease/api/{path}`（透传） | 容器全量端点；屏蔽 `logout` `captcha` `sms` `register` `setcookie` `cellphone` |

**凭证与状态**：`NETEASE_COOKIE_FILE=/app/secrets/netease_cookie.txt`（网易 `MUSIC_U`）——**已失效**。当前 ncm-api 为匿名态：`/song/url/v1` 仅免费曲可用，VIP / 无损不可得，末级回落 `https://ffapi.cn/int/v1/netease_url?id=&level=standard`（128k，见 2.2）；元数据 / 歌词 / 评论 / MV 匿名可用。

#### 2.1.2 kugou-api 端点

| 端点 | 用途 |
|---|---|
| `/song/url?hash=&quality=` | 出链（`128/320/flac/high`；`viper_*` 受限） |
| `/lyric` | 行级歌词（容器失败或为空时回落官方 `lyrics.kugou.com` + `krcs.kugou.com`，见 2.2） |
| `/search`（`type=album/mv`）、`/album/songs`、`/playlist/detail`、`/playlist/track/all`、`/playlist/tags`、`/top/playlist` | 搜索 / 专辑 / 歌单 / MV 检索 |
| `/video/detail`、`/video/url` | MV 详情与直链 |
| `/comment/music?mixsongid=&page=&pagesize=&folder=0` | 评论 |
| `/rank/list`、`/rank/audio`、`/artist/detail`、`/artist/audios`、`/artist/albums`、`/audio/related` | 浏览：榜单 / 歌手 / 相关曲目 |
| `youth/day/vip`、`youth/day/vip/upgrade`、`youth/union/vip`、`youth/month/vip/record` | 概念版 VIP 领取 / 状态（`server/routes/kugou_vip.py`） |
| `/kugou/api/{path}`（透传） | 容器全量端点；屏蔽 `logout` `captcha` `sms` `register` `setcookie` `cellphone` `user/update` |

**凭证与状态**：`KUGOU_TOKEN_FILE=/app/secrets/kugou_token.json`（`token`/`userid`/`dfid` 拼 cookie，TTL `COOKIE_REFRESH_S=1800` 秒刷新）。当前账户为非超级 VIP（`vip_type=0`）→ `viper_tape/viper_clear/viper_atmos` ⚠️ 不可达；`128/320/flac/high` ✅。裸容器 `/search` 需 cookie（`error_code 152`）。

#### 2.1.3 NAS 挂载与凭证文件（无值）

| 容器内路径 / 变量 | 存放指针 | 内容 | 状态 |
|---|---|---|---|
| `/app/secrets`（compose 只读挂载） | `dev: data/api-secrets/nas/musicAPI/`（NAS `/volume2/dev/data/api-secrets/nas/musicAPI`） | secrets 目录 | — |
| `/app/secrets/netease_cookie.txt` | 同上 | 网易 `MUSIC_U` | ❌ **已失效** |
| `/app/secrets/kugou_token.json` | 同上 | 酷狗概念版 token | ✅ 现行（非 VIP） |
| `SERVICE_TOKENS`（compose env） | `dev: data/api-secrets/nas/musicAPI/kwqq_service_tokens.json` | v2 服务令牌 JSON（scopes / generation） | ✅ 现行（`CREDENTIAL_GENERATION=2`） |

### 2.2 外网端点（按源）

#### 酷我（`server/adapters/kuwo.py`）

| 端点 | 用于 | 鉴权 | 状态 |
|---|---|---|---|
| `http://nmobi.kuwo.cn/mobi.s?f=web&source=kwplayerhd_ar_4.3.0.8_tianbao_T1A_qirui.apk&user=0&type=convert_url_with_sign&rid=&br=` | 主力出链（320k / `2000kflac` / `20900kmflac` / `20501kmflac`） | 匿名 | ✅ |
| `http://mobi.kuwo.cn/mobi.s?f=kuwo&q=<KuwoMusicClientUtils.encryptquery>`（`convert_url2`） | 备胎出链 | 匿名（库内置 `SECRET_KEY_SONG`） | ✅ |
| `http://musicpay.kuwo.cn/music.pay?newver=3&op=query&action=play&ids=` | 臻品档 `zply` / `zpga501` 预检（`N_MINFO`） | 匿名 | ✅ |
| `https://music.haitangw.cc/music/kw.php?id=&level=` | 兜底出链 | 匿名 | ✅ |
| `https://music.xcloudv.top/php/kuwo_backup_source.php`（POST `action=url&songid=&yz=5`） | 兜底出链 | 匿名 | ✅ |
| `http://www.kuwo.cn/search/searchMusicBykeyWord` | 元数据搜索 | 匿名 | ✅ |
| `http://search.kuwo.cn/r.s` | 专辑 / 歌手 / 歌单搜索（`search_multi` / `album` / `artist_works`） | 匿名 | ✅ |
| `http://newlyric.kuwo.cn/newlyric.lrc` | 行级 / 逐字（`lrcx=1`）歌词 | 匿名（库内置 `SECRET_KEY_LYRIC`） | ✅ |
| `https://m.kuwo.cn/newh5/singles/songinfoandlrc` | 元信息 / 歌词兜底 | 匿名 | ✅ |
| `http://ncomment.kuwo.cn/com.s` | 评论 | 匿名 | ✅ |
| `http://wapi.kuwo.cn/api/pc/bang/list`、`http://kbangserver.kuwo.cn/ksong.s`、`https://img4.kuwo.cn` | 榜单 / 榜单曲目 / 封面拼接 | 匿名 | ✅ |
| `http://wapi.kuwo.cn/api/pc/classify/playlist/getTagList`、`.../getTagPlayList`、`.../getRcmPlayList`、`http://mobileinterfaces.kuwo.cn/er.s` | 推荐歌单标签 / 歌单 / 专区曲目 | 匿名 | ✅ |
| `http://nplserver.kuwo.cn/pl.svc` | 歌单曲目 | 匿名 | ✅ |
| `https://m.kuwo.cn/newh5app/wapi/api/www/music/mvList`、`.../musicInfo`、`https://m.kuwo.cn/newh5app/wapi/api/v1/www/music/playUrl`（`type=mv`） | MV 目录 / MV 直链 | 匿名 | ✅（目录内在架可播；歌曲关联 MV 已下线 → `url:null`） |

#### QQ（`server/adapters/qq.py`）

| 端点 | 用于 | 鉴权 | 状态 |
|---|---|---|---|
| `http://175.27.166.236/kgqq1/qq.php?id=&type=json&level=exhigh\|lossless` | 兜底 relay（元力） | 匿名 | ✅ |
| `https://music.3e0.cn?server=tencent&type=url&id=` | 末位兜底 | 匿名 | ✅ |
| `https://c.y.qq.com/lyric/fcgi-bin/fcg_query_lyric_new.fcg`（Referer `https://y.qq.com/`） | 行级歌词 | 匿名 | ✅ |
| `https://vv.video.qq.com/getinfo` | MV 详情 / 直链 | 匿名 | ✅ |
| `https://c.y.qq.com/splcloud/fcgi-bin/fcg_get_diss_tag_conf.fcg`、`https://c.y.qq.com/splcloud/fcgi-bin/fcg_get_diss_by_tag.fcg`、`https://c.y.qq.com/qzone/fcg-bin/fcg_ucc_getcdinfo_byids_cp.fcg` | 浏览：歌单分类 / 歌单列表 / 歌单详情 | 匿名（Referer `https://y.qq.com/`，`Cookie: uin=`） | ✅ |
| `u.y.qq.com/cgi-bin/musicu.fcg` | 搜索 / 逐字歌词 / 评论 / 浏览 | 库内置常量 + 匿名 `Credential()`（见 1.7） | ✅ |
| `https://y.gtimg.cn/music/photo_new/...` | 封面拼接 | 匿名 | — |

#### 网易云（`server/adapters/netease.py`）

| 端点 | 用于 | 鉴权 | 状态 |
|---|---|---|---|
| ncm-api 容器各路由（见 2.1.1） | 搜索 / 出链 / 元数据 / 歌词 / MV / 评论 / 浏览 | `MUSIC_U` 已失效 → 匿名 | ⚠️ 仅免费曲出链；元数据等匿名可用 |
| `https://ffapi.cn/int/v1/netease_url?id=&level=standard` | 出链末级兜底（128k） | 匿名 | ✅ |

#### 酷狗（`server/adapters/kugou.py`）

| 端点 | 用于 | 鉴权 | 状态 |
|---|---|---|---|
| kugou-api 容器各路由（见 2.1.2） | 搜索 / 出链 / 歌词 / 评论 / MV / 浏览 / VIP | 账户 cookie（非 VIP） | ✅（`viper_*` ⚠️） |
| `https://songsearch.kugou.com/song_search_v2?format=json&keyword=&platform=WebFilter&page=&pagesize=` | 元数据搜索 | 匿名 | ✅ |
| `https://lyrics.kugou.com/search` → `https://krcs.kugou.com/download` | 行级 / 逐字（`fmt=krc`）歌词（`accesskey` 随候选返回） | 匿名 | ✅ |

#### 咪咕（`server/adapters/migu.py`）

| 端点 | 用于 | 鉴权 | 状态 |
|---|---|---|---|
| `https://c.musicapp.migu.cn/v1.0/content/search_all.do` | 搜索（歌曲 / 专辑） | 匿名 | ✅ |
| `https://c.musicapp.migu.cn/strategy/listen-url/h5/v2.4` | 出链（响应需库内解密） | 匿名 | ✅ |
| `https://app.pd.nf.migu.cn/MIGUM3.0/v1.0/content/sub/listenSong.do`（固定匿名 `userId` 模板） | 出链模板回落 | 匿名 | ✅ |
| `https://app.c.nf.migu.cn/MIGUM3.0/strategy/pc/listen/v1.0` | 歌词（`lrcUrl`；`mrcUrl` 无公开解密，不接入） | 匿名 | ✅ |
| `https://app.c.nf.migu.cn/MIGUM3.0/resource/album/song/v2.0` | 专辑曲目 | 匿名 | ✅ |
| `https://d.musicapp.migu.cn` | 封面前缀 | 匿名 | — |

#### 千千（`server/adapters/qianqian.py`）

| 端点 | 用于 | 鉴权 | 状态 |
|---|---|---|---|
| `https://music.91q.com/v1/search` | 歌曲 / 专辑 / 歌手 / 分类搜索（结果行内带 `lyric` URL） | 匿名 + 库内 MD5 签名（见 1.4） | ✅ |
| `https://music.91q.com/v1/album/info` | 专辑曲目 | 同上 | ✅ |
| `https://music.91q.com/v1/artist/song` | 歌手作品 | 同上 | ✅ |
| `https://music.91q.com/v1/song/tracklink` | 出链 | 同上 | ✅ |

> 千千无 by-id 歌词通道：歌词 URL 取自同一进程内最近一次搜索结果的 `lyric` 字段（进程内缓存上限 500 条；服务重启后未重新搜索的 id 返回空歌词）。

#### bilibili（`server/adapters/bilibili.py`）

| 端点 | 用于 | 鉴权 | 状态 |
|---|---|---|---|
| `https://api.bilibili.com/x/frontend/finger/spi` | 动态设备指纹（`buvid3`/`buvid4`，7 天 TTL） | 匿名 | ✅ |
| `https://api.bilibili.com/x/web-interface/search/type` | 搜索（带动态 buvid cookie） | 动态指纹；`BILI_SESSDATA` 可选 | ✅ |
| `https://api.bilibili.com/x/web-interface/view?bvid=` | 视频信息 | 同上 | ✅ |
| `https://api.bilibili.com/x/player/playurl?fnval=208&bvid=&cid=` | DASH 音频流（≤192k AAC；带 `BILI_SESSDATA` 解锁 Hi-Res/Dolby） | 同上 | ✅（匿名）+ ⚠️（无损需 cookie） |
| `https://www.bilibili.com/` | CDN 要求 `Referer` 头 | — | — |

### 2.3 我方凭证与服务令牌（仅指针，无明文）

| 凭证 | 作用域 | 存放指针 | 当前状态 |
|---|---|---|---|
| `API_KEY` | v1 入站鉴权（`X-API-Key` / `Authorization: Basic`），外网与 Lucky 中继来源；内网可信网段免 key（`TRUSTED_NETWORKS` / `UNTRUSTED_HOSTS=10.10.10.1`） | NAS `/volume2/docker/musicdl-api/.env`（键名见 `deploy/.env.example`；`deploy/docker-compose.yml` 注入） | ✅ 现行 |
| `SERVICE_TOKENS` | `/v2/*` 服务令牌（`X-Service-Token`）：`playback:issue` / `cache:invalidate` / `media:prepare`；与 `API_KEY` 独立 | `dev: data/api-secrets/nas/musicAPI/kwqq_service_tokens.json` → 注入 compose env | ✅ 现行（`CREDENTIAL_GENERATION=2`） |
| 网易 `MUSIC_U` | 原 ncm-api 黑胶 VIP 出链 | `dev: data/api-secrets/nas/musicAPI/netease_cookie.txt`（容器 `/app/secrets/netease_cookie.txt`） | ❌ **已失效** |
| 酷狗概念版 cookie | kugou-api / 透传的账户态 | `dev: data/api-secrets/nas/musicAPI/kugou_token.json` | ✅ 现行（非超级 VIP） |
| `BILI_SESSDATA` | bilibili 账号 cookie（解锁 Hi-Res/Dolby，可选） | compose env `BILI_SESSDATA`（`server/config.py`；默认空） | ⚠️ 可选；compose 未注入 → 当前匿名 |
| `kwqq_api_key` | webgui → kwqq-api 的 `X-API-Key`（出站；非入站 `API_KEY`） | webgui 容器 `/cfg/config.json`（或 env `MUSICDL_WEBGUI_KWQQ_API_KEY`；`examples/musicdlwebgui/config.py`） | 默认空（回环走可信网段免 key） |

### 2.4 fork 新增的库层文件（自行添加）

`musicdl/modules/utils/lyricfmt.py`（`upstream/master` 无此文件；fork commit `8f5ad41`）——逐字歌词解析与解密：

| 内容 | 用途 | 调用方 |
|---|---|---|
| `qrcdecrypt` / `qrc2lxlyric`（常量 `_QRC_KEY1`/`_QRC_KEY2`/`_QRC_KEY3`，仅符号，不写值） | QQ QRC 逐字歌词解密 → 洛雪格式 | `server/adapters/qq.py` `lyric_data` |
| `yrc2lxlyric` | 网易 YRC 逐字歌词归一 | `server/adapters/netease.py` `lyric_data` |
| `lrcx2lxlyric` | 酷我 LRCX 逐字歌词归一 | `server/adapters/kuwo.py` `lyric_data` |

歌词 / 元信息辅助（自行添加）：`server/adapters/kugou.py` 的 `_krc_to_lxlyric`（KRC 解密）、`server/adapters/base.py` 的 `parse_credits`（从歌词头部解析词 / 曲 / 编曲，各源无独立 credits 接口）。

---

## 三、现状要点

- **网易 `MUSIC_U` 已失效**：ncm-api 匿名态，`/song/url/v1` 仅免费曲；VIP / 无损不可得；出链末级为 `ffapi.cn` 128k。元数据、歌词（含逐字）、评论、MV 匿名可用。
- **酷狗账户非超级 VIP**：`viper_tape/viper_clear/viper_atmos` 不可达；`128/320/flac/high` 可用。
- **Cookie 与第三方解析链互斥**：`_parsewiththirdpartapis` 在带 Cookie 时直接返回空结果；酷我 / QQ 第三方链只在零 Cookie 客户端上走。
- **无损档**：生产 `ENABLE_LOSSLESS=true`；酷我 `master`/`surround51` 出 `mflac` + `ekey`，解密在消费方（`../adr/0002-decrypt-responsibility-consumer-side.md`）。
- 429 冷却按逻辑入口名统一（`kugou:container`、`netease:ncm-api`、`kuwo:relay.*`、`qq:relay.*` 等，`server/adapters/base.py` / `server/routes/passthrough.py`）。
- **库内置第三方解析链现状（2026-12-23）**：可用节点仅 QQ `vkeys`（flac）/ `cy`（mp3）/ `xunhuisi`（m4a）、酷我 `nxinxz` / `haitangw`（flac，后者间歇）、网易 `bileizhen` / `jfjt` / `gdstudio` / `byfuns`、Deezer `deemixer`（flac）；酷狗、汽水、Qobuz 第三方链全部不可用；Qobuz `zarzqbz` / `spotbyeqzz`、Deezer `zarz` 需浏览器交互验证（无会话时阻塞至超时）。可信第三方 key 仅 QQ `cy`（2/2）与网易 `bileizhen`（2/2）有效；`xianyuw`（QQ / 酷狗 / 网易）均被封禁；`xcvts` / `317ak` / `nki` / `xingmian` / `cunyu` / `xunjinlu` / `yyy001` 因限流或端点故障无法验证。
- 本文不含任何密钥 / Cookie / 令牌明文；引用 / 探测时到 2.1.3、2.3 的指针处取值。
