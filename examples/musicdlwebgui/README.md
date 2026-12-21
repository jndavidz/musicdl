# musicdl-webgui

易用的 musicdl Web 下载界面（参考原作者 `examples/musicdlgui` PyQt5 版重新设计）。

## 功能特性

| 需求 | 实现 |
|------|------|
| 选择平台 | 18 个平台分四组：kwqq-API 六源 / 自有直连 / 聚合网关 / 扩展平台 |
| 平台搜索结果数量 | 每个平台 chip 独立步进器（1–30），点击平台名启用/停用 |
| 下载目录固定一个 | 所有平台的文件统一落盘到 `download_dir`，**无任何平台子目录、无 pkl** |
| 文件命名易读 | 默认 `{artist} - {title} - {album}.ext`，缺失要素自动省略，重名自动 `(1)` |
| 音质级别 | 无损优先 / 仅无损 / 320k / 128k / 不限；跨平台同曲按偏好自动择优 |
| 单曲单文件 | 歌词 + 封面 + 标题/歌手/专辑标签全部嵌入音频文件（默认不生成 .lrc 外挂） |

其他：SSE 实时进度（百分比/速度）、失败单条重试、整批取消、命名模板自定义、设置持久化、**下载队列持久化**（进程被杀/重启后自动恢复未完成任务，直链按 source+id 重新解析）。

## 快速开始

```bash
cd /mnt/d/_work/repos/musicdl
uv run python examples/musicdlwebgui/app.py            # 默认 http://127.0.0.1:3004
```

常用参数：

```bash
--host 0.0.0.0 --port 3004          # 局域网访问（建议同时配置 api_key）
--download-dir /mnt/d/MusicDL       # 覆盖并持久化下载目录
```

依赖见 `examples/musicdlwebgui/requirements.txt`（fastapi/uvicorn/pydantic）与 `server/requirements.txt`；musicdl 本体以 editable 安装即可。

## 混合架构：kwqq-API 六源 + 进程内库

自 `api-server` 分支的 kw-qq-music-api（`docs/reference/API-REFERENCE.md`）上线后，webgui 采用双后端：

| 分组 | 平台 | 后端 | 特点 |
|------|------|------|------|
| kwqq-API 六源（自有账户态） | 酷我/QQ/千千/咪咕/**网易云·自有/酷狗·自有** | NAS `kwqq_api_base` 服务 | 元数据搜索(~0.3s) + 按 id 二段解析；网易走 MUSIC_U、酷狗走容器背书，可出**账户态无损**；带熔断与缓存 |
| 直连匿名链 | 网易云·直连 / 酷狗·直连 | 进程内 musicdl 库匿名链 | 不依赖 NAS，自有版离线时的备份路径 |
| 聚合网关 | TuneHub / GDStudio | 进程内库 | root_source 标注真实上游 |
| 扩展平台 | B站/汽水/歌曲宝/音乐岛/小白/MyFreeMP3/JBSou/MP3Juice | 进程内库 | 稳定性不一 |

工作方式：

1. API 组搜索只取元数据（质量徽章显示「待解析」，ext/大小在下载时才确定）；
2. 下载时二段式 `GET /{source}/song/url?id=&quality=` 出链 → 交给通用下载器落盘，
   标签/歌词(`/{source}/lyric`)/封面(`/{source}/song/info`)嵌入逻辑与库源完全一致；
3. 音质偏好映射：无损优先/仅无损→`flac`、320k→`320k`、128k→`128k`、不限→`auto`；
   NAS 端 `ENABLE_LOSSLESS=false`(默认) 时 flac/hires 返回 403 → 自动回退 auto 并在队列标注；
4. API 连通状态在平台区「● 在线/○ 离线」实时展示；离线时六源搜索失败，可改勾自有组。

配置（`config.json`）：`"kwqq_api_base": "http://10.10.10.2:3003"`、`"kwqq_api_key": ""`
（外网访问才需要 key，内网免）。

## ⚠️ 禁止事项（会静默降级音质/权益的操作）

1. **不要把任何 MUSIC_U / 个人 cookie 注入「直连」client**（`get_client()` 已硬编码空 cookies 并注释警告）：
   musicdl 的镜像解析器以 cookie 身份做门控 —— netease 带非默认 cookie 会整段跳过镜像解析、
   酷我带任意 cookie 会禁用第三方链。直连通道的准母带产出(37.8)正是靠零 cookie 的镜像 API。
2. **不要把库内公共 MUSIC_U 提取进 ncm-api 的 NETEASE_COOKIE**：该共享号已失效(实测 profile=None)，
   写入只会把 ncm-api 从你的 88VIP(jyeffect 21.4 + 官方在架高解析) 降级为匿名 320k。88VIP cookie
   应始终保留在 compose 的 `NETEASE_COOKIE`。
3. **不要给 kwqq-api 容器关闭 `ENABLE_LOSSLESS` 后仍期待无损**：webgui 会自动回退 320k 并标注，
   但想要真无损请保持 `true`。

## 音质映射总表（调查实证后的最终落地）

### webgui 音质偏好 → 各后端实际请求

| webgui 偏好 | kuwo(API) | netease(API·自有) | kugou(API) | migu(API) | qq/qianqian(API) | 直连/聚合源 |
|------------|-----------|-------------------|------------|-----------|------------------|------------|
| 母带优先 | `master`（20900kmflac 匿名 192k/24bit，mflac+ekey 自动解密） | jymaster→dolby→sky→jyeffect→hires 尝试链 | `high`（实测 24bit/44.1k FLAC） | SQ/ZQ（匿名假无损，实下 MP3） | HR/3000（48k/24bit 入门 Hi-Res） | 内置恒为最高档序 |
| 无损优先 | `2000kflac`（~1647kbps CD 抓轨） | lossless | `flac`（16bit/44.1k） | SQ（假无损） | SQ/3000 | 同上 |
| 仅无损 | 同无损优先，交付非FLAC即跳过 | 同左 | — | — | — | 同上 |
| 320k / 128k | 对应码率档 | standard/exhigh | 320/128 | HQ/PQ | 320/128 | 同上 |
| 不限 | auto | exhigh(320k) | 320(=auto) | HQ | 320 | 同上 |

### 库直连源内置档序（已全部是"最高→最低"，无需配置）

| 直连源 | 解析档序（从高到低） |
|--------|--------------------|
| 网易云·直连 | `jymaster → jyeffect → sky → hires → lossless → dolby → exhigh → standard`（八级 Eapi，实测峰值 37.8 MB/min 准母带）|
| 酷狗·直连 | 第三方 API 组：`viper_tape/viper_clear/viper_atmos/flac/high/320/128` 与 `hires/lossless/exhigh`（蝰蛇系上游未交付可用文件，实测上限 CD 7.3）|
| 酷我·直连 | nmobi `master(20900kmflac 匿名 192k/24bit)/surround51(20501kmflac 6ch)/flac(2000kflac)` + 20000kflac 系（kv：webgui master 偏好已接 ZHENPIN_BR）|
| QQ·直连(l1组) | vkeys `[7,9,10,8,6,5]` · xingmian `flac24bit/hires/flac/320k` · xcvts/lxmusic `[999…]`（HR 实测 40.8）|
| TuneHub | parse API `flac24bit→flac→320k→128k`(kuwo/qq) + meting `400/380/320/128`(netease) |
| GDStudio | br=`999/740/320/192/128` |
| 千千/咪咕/小站群 | 3000 / SQ-ZQ / flac-wav 直链（CD 上限）|

> 说明：webgui 的音质偏好下拉**仅对 kwqq-API 六源生效**（下发 quality 参数）；直连与聚合源
> 由 musicdl 库固定按最高→最低档序解析，偏好只影响结果排序与择优。

### 实测能力矩阵 v4（2026-08 采样 + 2026-09-07 四平台无损参数实测，详见 docs/reference/QUALITY-MATRIX.md）

| 渠道 | 请求的最高档 | 实测交付上限 (MB/min) | 高解析(17-42) | 母带(≥42) |
|------|------------|---------------------|:---:|:---:|
| **网易云·直连** (库内置公共 MUSIC_U) | 库八级档 jymaster→standard | **37.8**（《晴天》175.8MB flac）| ✓ 准母带 | ✗ 未命中 |
| QQ 音乐 (l1 SVIP 解析器组) | HR Hi-Res | **40.8**（《又见炊烟》104MB）| ✓ 贴母带线 | ✗ 差一线 |
| 网易云·自有 (88VIP 黑胶, ncm-api) | jymaster→hires 官方尝试链 + ffapi 128k 保底（解灰镜像按策略移除）| **jyeffect 21.4** / 灰色曲目 ffapi 128k | ✓ | ✗ 需SVIP |
| 酷我 (API 匿名) | **master=20900kmflac**（2026-09-07 匿名打通）| **~39.8-41.7（192k/24bit 母带实下）**| ✓ | ✅ 母带实命中（按规格即母带）|
| 酷狗·自有 (概念版非VIP) | quality=**high** | flac ~11.8（16bit CD）；**high 实测 24bit/44.1k FLAC**（2026-09-07 头字节确认）；viper 三档 status=2（需超级VIP） | ✓（24bit 入门）| ✗ viper 需超级VIP+付费包+解密器 |
| **酷狗·直连** (库第三方API含蝰蛇档) | viper_tape/viper_clear/flac | flac 7.3（蝰蛇系上游未交付可用文件）| ✗ | ✗ |
| 千千 | rate=3000 | flac 12.3-13.8（CD 级；部分曲 48k/24bit 入门 Hi-Res，**非母带**）；版权库窄 | ✓（仅 48k/24bit 曲）| ✗ |
| 咪咕 | SQ/ZQ flag | **假无损（实下 3.9MB MP3，2026-09-07 实测）；真无损需会员 Cookie** | ✗ | ✗ |
| TuneHub | flac24bit 仅限 kuwo/qq parse API；netease 子源走 meting ≤400kbps | kuwo 子源 ~12.5；qq parse 服务常无响应 | ✗ | ✗ |
| GDStudio | br=999 压缩封顶 | 同曲直连 36-41 被压至 ≤19 | 边缘 | ✗ 设计性压缩 |
| 小站群 LIVEPOO/TWOT58/GEQUHAI/MITU/JCPOO/FLMP3 | flac/wav 直链 | 6–10（CD 级）| ✗ | ✗ |

要点：
- **严格母带已实测命中：酷我 master（20900kmflac，2026-09-07 匿名直出 192k/24bit）**。
  「网易云·直连」37.8 与「QQ HR」40.8 仍为按规格推定的准母带（24bit 转制）。
  分级体系按实测体积如实标注，不信任上游档名（见 docs/reference/QUALITY-MATRIX.md）。
  ⚠️ 注意：直连通道的高 mbpm 样本多为翻唱/重制版本；同曲严格对照证实 QQ 双通道
  字节级一致、网易官方在架曲目仅「自有」可解（直连搜索不含官方版权版本）。
- 高解析的稳定来源：**酷狗 high（24bit/44.1k，概念版 Cookie 免 VIP，2026-09-07 实测）**、
  网易·自有(88VIP 在架曲目 jyeffect 18-22)、QQ HR(38-40.8)、网易云·直连(翻唱/重制长尾, 视上传而定)。
- 聚合网关(TuneHub/GDStudio)存在压缩陷阱：同曲直连 36-41 的源经它们只有 ≤19。
- 库内置公共 cookie 权益可能随上游变动 —— 「直连」通道规格以实际 resolve 为准。

## 部署到 NAS（容器，2026-10-28 新增）

正式部署形态：webgui 与 kwqq-api **同一个镜像、两个容器**跑在 NAS 上，下载直接写 NAS 本地盘
（不走 SMB，慢且依赖挂载）。

```bash
# 镜像在 WSL 侧构建，再传 NAS（DS416play 本机构建太慢）
cd /mnt/d/_work/repos/musicdl && bash deploy/deploy.sh
```

compose 服务 `musicdl-webgui`（`deploy/docker-compose.yml`）要点：

| 项 | 值 | 说明 |
|---|---|---|
| 镜像 | `musicdl:latest`（与 api 同一个镜像，只换 `command`） | webgui 依赖是 server 依赖子集，零额外增重 |
| 网络 | `network_mode: host` | 3004 直绑宿主；回环访问 `127.0.0.1:3003` 属可信网段，免 key |
| 卷 | `/volume1/music:/music` | 曲库共享（`\\10.10.10.2\music`），`download_dir=/music/download` |
| 卷 | `/volume2/docker/musicdl-webgui:/cfg` | `MUSICDL_WEBGUI_CONFIG=/cfg/config.json`、`XDG_STATE_HOME=/cfg/state` |
| 启停 | `restart: "no"`（按需） | 平时不用：不开机自启、崩溃不自动拉起。`docker start musicdl-webgui` 起 / `docker stop musicdl-webgui` 停 |

配置注入用环境变量（`MUSICDL_WEBGUI_DOWNLOAD_DIR` / `MUSICDL_WEBGUI_KWQQ_API_BASE` /
`MUSICDL_WEBGUI_KWQQ_API_KEY` / `MUSICDL_WEBGUI_HOST` / `MUSICDL_WEBGUI_PORT`），优先级高于
`config.json`——镜像与 compose 里不需要塞整份配置。⚠️ `deploy.sh` 已排除 `config.json`：本机配置含
api_key，不会被同步到 NAS 源码目录。

**权限陷阱**：容器以 root 写 Synology 共享，文件会得到 `000` 权限（Synology ACL 生效），下游
（Lyrion / 群晖套件）读不到。webgui 落盘后显式 `chmod`（默认 `644`，`MUSICDL_DOWNLOAD_FILE_MODE` 可调）。

验收：`... examples/musicdlwebgui/tests/test_smoke.py http://10.10.10.2:3004`（远程目标时文件系统类断言自动
`SKIP`，只校验返回路径形状）。

## 下载目录指向群晖（/volume1/music/staging/musicdl）

> 仅当 webgui 跑在**其他机器**（如家庭 PC 的 WSL）时才需要挂载；跑在 NAS 容器内直接用卷，无需本节。

`config.json` 默认 `download_dir=/volume1/music/staging/musicdl`（K-02 统一暂存根）。WSL2 需先把群晖同路径挂载进来
（挂载点与 NAS 路径一致，配置两端通用）：

```bash
# 前置: DSM 控制面板 → 共享文件夹 → music → 编辑 → NFS 权限 → 新增:
#   网段 10.10.10.0/24 · 可读写 · Squash 无映射 · 允许子文件夹装载
sudo bash examples/musicdlwebgui/scripts/mount-nas-music.sh        # NFS(推荐,免凭证)
sudo bash examples/musicdlwebgui/scripts/mount-nas-music.sh --smb  # 或 SMB 回退
```

脚本会写 `/etc/fstab` + systemd automount（断网不阻塞启动、空闲自动卸载），并以运行用户验证
`download/` 可写。

## 配置

首启自动生成 `examples/musicdlwebgui/config.json`（可用环境变量 `MUSICDL_WEBGUI_CONFIG` 改位置）：

```jsonc
{
  "download_dir": "/volume1/music/staging/musicdl",  // 统一暂存根（K-02），不写库根 lossless/ 或 mp3/
  "naming_template": "{artist} - {title} - {album} - {source}",  // 暂存名含平台 provenance（K-02）
  "quality_pref_default": "lossless_first",     // lossless_first|lossless_only|320k|128k|any
  "dedupe_default": true,                       // 跨平台同曲择优去重
  "save_lrc_sidecar": false,                    // true 时额外保存 .lrc 文件
  "concurrency": 3,                             // 同时下载并发数(重启生效)
  "search_timeout_s": 45,                       // 单次搜索总超时
  "max_limit_per_source": 30,
  "api_key": "",                                // 入站鉴权：非空时所有请求需 x-api-key 或 Basic Auth（出站 kwqq_api_key 是另一项）
  "kwqq_only": false,                           // 严格来源模式：只允许 kwqq-API 六源，禁用库兜底
  "outbox_dir": "",                             // 完成事件 outbox 目录（空 = <download_dir>/.outbox）
  "max_queued_items": 200,                      // 跨任务未完成条目上限，超出创建任务 503
  "platform_defaults": {"qq": 5, "netease": 5}
}
```

## API 一览

| Method | Path | 说明 |
|--------|------|------|
| GET  | `/api/config` · PUT `/api/config` | 读取/更新配置 |
| POST | `/api/search` | `{keyword, sources: {"qq": 5}}` → 合并结果（含质量档位/大小/时长/来源） |
| POST | `/api/downloads` | `{keys, quality_pref, dedupe}` → 创建下载任务 |
| POST | `/api/select320` | `{artist, title, platforms?}` → 走统一四平台 320k 选源（K-01/K-02），落 `staging/musicdl`、写基础标签与 `<file>.meta.json`（含确定性 track 兜底 1，供 Songloft 整理器补全）、只通知整理器 |
| GET  | `/api/tasks` · `/api/tasks/{id}` | 任务列表/快照 |
| GET  | `/api/tasks/{id}/events` | SSE 实时进度流 |
| POST | `/api/tasks/{id}/retry` · DELETE `/api/tasks/{id}` | 单条重试 / 整批取消 |
| GET  | `/api/stats/dedupe` | dedupe 胜出来源计数（10min 节流落盘 `.state/dedupe_stats.json`，重启恢复；ADR-0001 兜底通道再议数据） |
| GET  | `/api/outbox` | 已完成下载的 outbox 只读视图（K-02：`notify=organizer`、`ingest=false`，只通知整理器，不直接触发 Songloft 扫描入库） |
| GET  | `/healthz` | 存活探针 |

## 设计说明（库耦合契约）

库耦合契约（2026-10-27 架构审查 C5 定案，替代旧"零改动库"声明）：**允许的库耦合 = 下述
显式清单，数量只减不增；新增耦合须在本节记录理由。** patch 现状：1 项（扩展点）。

- **统一目录**：`search(persist_results=False)` 跳过库默认的 `<平台>/<时间 关键词>` 目录与 pkl；
  下载前覆写 `SongInfo.work_dir/_save_path` 指向固定目录。
- **单曲单文件**：设 `SongInfoUtils.lrc_saver`（**库级扩展点**，batch-5 批准）为配置感知回调，
  歌词仅走 `embedlyrics` 嵌入（MP3-USLT / FLAC-LYRICS / M4A-©lyr）；封面经 `embedcover` 嵌入；
  基础标签经 `embedbasictags` 写入。`save_lrc_sidecar=true` 时回调内转调原 `savelrctofile`。
- **进度**：`ProgressStub` 以 duck-typing 作为 progress 回调适配器（库的 progress 参数本质是
  回调通道，batch-5 起库侧接受任意 duck-typed progress 含 None=no-op），回调写入内存任务状态，
  SSE 每 600ms 推快照。非库 patch。
- **音质档位**：按扩展名 + 大小/时长估算码率分级 hires/lossless/320k/128k/low/other，
  用于结果徽章、"仅看无损"过滤与同曲择优。
- **兜底通道定位**（ADR-0001）：API 为主，六源 lib 直连**冻结保留**为兜底——其重搜索
  （逐候选解析直链）是自足性的来源，不切换 metadata-only 搜索。
  `GET /api/stats/dedupe` 持续累计"同曲双通道竞争时谁胜出"（10min 节流落盘、停机 flush、启动恢复）：
  若监控窗口内 lib 胜出趋近于零且无 API 故障，可按 ADR-0001 再议条款删除六源 lib 通道。
- **队列持久化（D2 / K-05 身份白名单）**：任务快照原子写入 `.state/download_tasks.json`（最近 20 个
  任务，version 2），仅在任务/条目状态跃迁时写盘 + 停机 flush。快照只存**身份**：api 条目 = TrackRef
  （source + id + 仅影响身份的 extra：migu `copyrightId`、bilibili `cid`/`page`），lib 条目 = 平台 +
  原生 identifier；**URL、Cookie、ekey、api_extra 一律不落盘**（伪造 source/extra/ekey 不被信任）。
  恢复/重试时 api 条目按 TrackRef 重走 `/song/url`，lib 条目按 identifier（兜底 normkey+ext）重新
  搜索；`downloading` 条目按 `_inflight` 删除临时残留后重新入队。快照无法识别（或严格模式下违反
  来源策略）时条目落为 **`paused`**，不自动重跑——运行期旧下载仍可按 ADR-0002 使用 ekey。
- **严格来源模式（K-05）**：`kwqq_only=true` 时搜索、创建、恢复、重试统一只允许 kwqq-API 六源，
  进程内库兜底被禁用（非严格模式保持 ADR-0001 冻结兜底，不扩功能）。
- **原子发布 + outbox（K-05）**：下载先写同文件系统隔离目录 `<download_dir>/.tmp/`（中间件/加密件
  同样隔离），完成后单次 `os.replace` 发布到库根目录；发布路径必须位于下载根内（防穿越），目标
  已存在即中止。成功后写有界 outbox（默认 `<download_dir>/.outbox`，`completed-<id>.json`，
  上限 500 条、按 mtime 淘汰）。K-02 起每条通知带 `notify=organizer` / `ingest=false`：**只通知整理器入口，
  不再直接触发 Songloft 扫描入库**；同一条完成事件重复发布只产生一个文件，中断的下载不会在库里留下半文件。
  `GET /api/outbox` 可只读查看。
- **有界队列**：`max_queued_items`（默认 200）限制跨任务未完成条目总数，超出时创建任务返回 503。

## 冒烟测试

```bash
XDG_STATE_HOME=$PWD/.state uv run python examples/musicdlwebgui/tests/test_smoke.py http://127.0.0.1:3004 尾戒
# 离线（无网络/无 NAS）：in-process 起 app，桩掉搜索/解析/下载，校验身份快照、原子发布、outbox、
# kwqq_only、路径穿越、中断清理、容量与入站鉴权
XDG_STATE_HOME=$PWD/.state uv run python examples/musicdlwebgui/tests/test_offline.py
```

校验：搜索返回结构 → 创建任务 → SSE 进度收敛 → 文件位于 download_dir 根目录（无子目录/pkl/.lrc）→
文件名符合三要素模板。
