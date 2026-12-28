# 测速与端点状态复核 SOP

> 分级：L1 权威｜状态：现行｜更新：2026-12-23｜权威性：musicdl 测速/探测流程、指标口径与结果解读的唯一流程文档
> 工具：`scripts/bench/`（用法见 [scripts/bench/README.md](../../scripts/bench/README.md)）｜依据：`repos: musicdl` 现行代码与实测
> 配套：状态总册 [MUSIC-SOURCES-REGISTRY.md](MUSIC-SOURCES-REGISTRY.md)｜平台能力端点 `dev: docs/media/music/platform-endpoints-and-methods.md`｜接口契约 [API-REFERENCE.md](../reference/API-REFERENCE.md)

## 1. 定位与原则

- **测速是主动体检，不是常驻监控**：日常健康看服务被动指标（`/status` 的 parser `attempts/ok/last_ms/fail_streak/cooled_down` 与 `/metrics` 的请求延迟、`parser_up`、缓存命中）；主动测速用于变更验收、上游同步后复核、月度体检、解析链排序决策。
- **只读**：只调用查询类端点；不调 VIP 领取、缓存失效、logout 等变更接口；媒体只 Range GET 采样（默认 4 MiB、上限 8 MiB），不下载整曲。
- **不写生产热路径**：不把测速逻辑放进 `AudioLinkTester`、adapter 或请求处理链路；脚本独立运行，不占用每源 worker 名额，也不碰生产 `ParserHealth`。
- **原始结果不入库**：输出落 `~/temp/musicdl-bench/<UTC 时间戳>/`（ext4 运行态）；只有改变权威文档状态的结论摘要才进 `docs/`。
- **凭据不进脚本/输出**：夹具只含曲目 id 与关键词；上游内置密钥由库内部使用；需要鉴权目标时仅用环境变量 `KWQQ_API_KEY`；输出经 `redact.py` 脱敏，禁止写入 key/token/cookie/Authorization。

## 2. 自动测速调度结论

**首期不做自动调度**；采用“手动 / 事件触发 + 与基线对比”。

理由：

1. 已有 `/status`、`/metrics` 被动信号覆盖日常健康；主动测速若无人消费只会积累噪声。
2. 定时请求第三方端点会触发限流/封禁，污染生产共享 IP 与内置 key 池；放进 API 进程还会占用源容量与污染 parser 冷却状态。
3. 代码目前没有消费测速结果自动改排序或告警的路径。
4. GitHub Actions 出口 IP 与 NAS/家庭网络不同，且连不到 NAS 容器（ncm-api / kugou-api），数据不具代表性。

**重新评估触发条件**：出现“趋势图 / 自动回归告警 / 自动选路”消费方。届时也只走 **NAS DSM 定时任务**（脚本下发沿用 `repos: dual-pc-infra/shell` 真源与日志目录），不进 API 进程：

- 周级、夜间、`runs=1`；只跑 `service` + `media`；`parsers` 仍保持手动执行。
- 结果写 NAS 运行日志目录（ext4、不入库），仅在失败或超阈值时告警；**不自动改文档、不自动改解析链顺序**。

## 3. 测速套件与指标

| 套件 | 对象 | 指标 | 默认用例 |
|---|---|---|---|
| `service` | kwqq-api HTTP 门面（本机或 NAS `:3003`） | `elapsed_ms`、业务 `code`、`cached`、`parser`、`ext` | `/healthz`、`/{source}/search`（首测冷、后续 repeat）、`/{source}/song/url`（auto；cached 与 cold 分组）、`/{source}/song/info`、`/{source}/lyric`；`--all` 追加 browse/评论/MV |
| `media` | `/song/url` 给出的最终直链（CDN 层） | `ttfb_ms`、`throughput_mibps`、`sample_bytes`、`magic` | 每次重新解析直链后 Range GET 前 4 MiB；校验 `fLaC`/`ID3`/`OggS`/`ftyp`/`RIFF`/mp3 同步字/QMC 头 |
| `parsers` | 库 `_parsewiththirdpartapis` 的每个 parser、官方路径 | `elapsed_ms`、`status`、`ext`、`size_bytes` | 每源固定曲目；逐 parser 独立子进程执行，单次硬超时默认 12s；交互验证类（zarz/spotbye/arcod）默认记 `skipped` |

**统一状态枚举**：`ok`、`degraded`、`failed`、`timeout`、`rate_limited`、`unsupported`、`gated`、`skipped`。

- `501` 能力缺省记 `unsupported`；`ENABLE_LOSSLESS=false` 时无损档 403 记 `gated`，不计失败。
- `skipped` 不计入 evaluated 与成功率；交互类 parser 不触发浏览器验证，避免阻塞等待。
- 延迟只对 `ok` 的样本取 median/min/max；N<5 不报 p95。

**统计与基线口径**：

- `--runs` 默认 3；service 的冷/缓存分组分别汇总（`song.url.auto.cold` 与 `.cached`），不混算。
- 一次对比必须同一 vantage（WSL 出口 / NAS 内网分开），`meta.json` 记录 UTC 时间、hostname、target、git commit+dirty、Python 版本、服务端 `target_settings`（`enable_lossless`、`tester_timeout` 等）。
- 基线对比（`--baseline summary.json`）：基线 `ok` 而现在非 `ok` → `regression`；延迟超过基线 2 倍且增量 >100ms → `regression`；末尾 `missing` 表示基线用例在当前不存在。`--strict` 下存在 regression/missing，或无基线时 service/media 出现 `failed`/`timeout`/`rate_limited`，退出码非 0。

## 4. 固定夹具与能力表

夹具真源：`scripts/bench/fixtures.py`（无凭据）。

| 源 | 搜索关键词 | 固定 id / 说明 | 歌词 | 备注 |
|---|---|---|---|---|
| `netease` | 林俊杰 江南 | `108914`（VIP 对照）；免费曲 `108779` | ✅ | 当前 `MUSIC_U` 失效，VIP 档仅作失败/gated 对照 |
| `qq` | 周杰伦 晴天 | mid `0039MnYb0qxYhV` | ✅ | 第三方链/官方路径都测 |
| `kugou` | 周杰伦 晴天 | FileHash `B3A52A7A958BF0AED0EBFBA2E9A818B7` | ✅ | 服务侧走 kugou-api 容器 |
| `kuwo` | 周杰伦 晴天 | rid `228908` | ✅ | 含臻品/官方路径 |
| `migu` | 周杰伦 晴天 | 搜索派生 id + `copyrightId`（必带） | ✅ | 缺 `copyrightId` 会记录失败 |
| `qianqian` | 林俊杰 江南 | 搜索派生 TSID | ✅ | 歌词靠同进程先搜索的缓存，service 先 search 再 lyric |
| `bilibili` | 周杰伦 晴天 | 搜索派生 BV | ❌ | 多 P 由 adapter 默认 `pages[0]`；无标准歌词 |
| `soda` | — | `7512402632118503441`（库解析夹具） | — | 无 kwqq-api adapter，仅进 `parsers` |

## 5. 运行步骤（SOP）

1. **确定目的与时点**：变更验收（改 adapter/parser 前后各跑一次）、上游同步后、端点状态变化时、月度体检。
2. **准备环境**：在 WSL 用可执行的 Linux Python 环境（如 `~/temp/musicdl-venv`）；NAS 侧不需要在容器里跑，从 WSL 指向 `http://10.10.10.2:3003` 即可。
3. **跑基线/现状**：先 `service`（+ `media`）；需要看库内置解析链时再跑 `parsers`（先限定 `--source`、`--runs 1` 控制第三方请求量）。
4. **看结果**：核对 `summary.md` 的 `statuses`、median；重点区分 `failed/timeout/rate_limited` 与 `unsupported/gated/skipped`；与上次同 vantage 的 `summary.json` 做 `--baseline` 对比。
5. **落盘结论**：若端点存活或交付档位发生变化 → 更新 [MUSIC-SOURCES-REGISTRY.md](MUSIC-SOURCES-REGISTRY.md) 与平台端点文档对应行（只写状态与日期，不写凭证明文）；若仅延迟波动 → 留在本次运行目录，不修改文档。
6. **收尾**：原始输出保留在 `~/temp/musicdl-bench/`（按需清理）；不要把 results.jsonl 或含 URL 参数的输出提交到 git。

## 6. 结果解读与维护

- 同一源在不同网络路径（NAS 内网 vs WSL 公网出口）数值不可直接比较；跨时间比较只与同 vantage 基线比较。
- 第三方端点失败原因以 `detail.error`（已脱敏）为准；因端点故障导致 key 不可验证时标 `failed/timeout`，不要写成“key 失效”；仅在拿到明确的 401/403/封禁语义时更新凭证状态。
- 交互验证类 parser 默认跳过；需要复测时先在人工环境完成验证（不在无人值守脚本里等待交互），不要移除跳过保护。
- 新增库 parser 或上游同步后：运行 `python scripts/bench/tests/test_offline.py`；若报“parser coverage”缺失，先在 `fixtures.py` 登记 parser（并同步状态总册），再跑 live。
- 服务端如果新增缓存字段/路由：在 `targets.py` 的 `classify` 与 `suites/service.py` 补分类与用例；保持冷/缓存分组口径不变。
- 自动调度仅在“自动测速调度结论”节的条件出现后另行评估；届时调度脚本放 `repos: dual-pc-infra/shell`，本仓只保留测速 CLI。

## 7. 验证

- 离线：`python scripts/bench/tests/test_offline.py`（统计/基线、状态分类、脱敏、魔数、fixtures 与 parser 方法覆盖，零网络）。
- Live 抽查：`--suite service,media --target http://10.10.10.2:3003 --runs 1`；`--suite parsers --source qq,kuwo --runs 1 --parser-timeout 12`（确认交互类跳过且死节点不会阻塞）。
- 文档门禁：`bash scripts/run-doc-checks.sh` 与三区一致性检查。
