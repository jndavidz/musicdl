# musicdl 项目指令

> **分级**：L0 指令（仓级权威 · agent 每轮必读）｜**更新**：2026-12-15
> **全局规则**：`dev: agent/pi/AGENTS.md`｜**文档纪律主本**：`dev: docs/doc-discipline.md`
> 路径前缀：`ws:` = 本仓根｜`dev:` / `repos:` 见全局 AGENTS.md「环境基线」
> **上游文档不改**：`docs/` 下 readthedocs 官方文档（`index.rst` toctree 引用 + sphinx 配套）属上游，常拉取、不本地改；本地改动登记为 fork 分歧并补 ADR。

## 1. 定位与仓库拓扑

`CharlesPikachu/musicdl` 的 fork：纯 Python 音乐下载库。本仓在其上扩展出三件套——**核心库**（`musicdl/`）、**kw-qq-music-api 服务**（`server/`，FastAPI 多源解析 API）、**Web 下载界面**（`examples/musicdlwebgui/`）。

| 分支 | 角色 |
|---|---|
| `api-server` | **唯一开发分支**：`server/`、webgui、`docs/` 与库层增强全在这条线上 |
| `master` | 上游镜像（`upstream` = CharlesPikachu/musicdl）；历史快照，**落后上游，暂不随上游更新** |
| tag `archive/hifi` | 已归档前库层增强分支，勿在其上开发 |

同步上游：在 `api-server` 上 `git fetch upstream && git merge upstream/master`（单分支治理）；SOP 见 `docs/plan/UPSTREAM-SYNC-SOP.md`。

## 2. 开发与验证循环

uv 工作流，Python 3.12，`.venv` 已就绪。

```bash
# 依赖（requirements 变更后重跑；-e . 让 server/ 直接 import 核心库）
uv pip install -p .venv/bin/python -r requirements.txt -r server/requirements.txt -e .

# 起 API 服务（3003；XDG_STATE_HOME 前缀不可省）
XDG_STATE_HOME=$PWD/.state .venv/bin/python -m uvicorn server.app:app --host 127.0.0.1 --port 3003
```

**验证 = 离线 + live 双轨冒烟**（本仓无 pytest 单测；`server/app.py` 是 `create_app(settings)` 工厂，adapters / 缓存可注入替换）：

| 轨道 | 命令 | 覆盖 |
|---|---|---|
| 离线 | `XDG_STATE_HOME=$PWD/.state uv run python server/tests/test_offline.py` | 信封 / 鉴权 / 缓存 / 音质表契约 |
| 离线 | `uv run python server/tests/test_contract.py` | v2 TrackRef / 凭据 / 严格播放 profile |
| 离线 | `uv run python server/tests/test_concurrency.py` | 超时 / 容量 / waiter 有界 / 迟到结果 |
| 离线 | `uv run python server/tests/test_resilience.py` | singleflight / 429 冷却 / 受限失效 |
| 离线 | `uv run python examples/musicdlwebgui/tests/test_offline.py` | webgui 身份快照 / 原子发布 / outbox / 鉴权 |
| live | `uv run python server/tests/test_smoke.py http://127.0.0.1:3003` | 默认档 kuwo/qq/migu/qianqian（公网匿名） |
| live | `uv run python server/tests/test_smoke.py http://127.0.0.1:3003 --all` | 追加 kugou/bilibili + passthrough（需 NAS 容器） |

webgui 同构验证：`XDG_STATE_HOME=$PWD/.state uv run python examples/musicdlwebgui/app.py`（3004）起服务后跑 `examples/musicdlwebgui/tests/test_smoke.py http://127.0.0.1:3004`。
**收工判据**：改动组件对应的离线 + live 默认档全 PASS；kugou/bilibili/passthrough 以 NAS 部署后 `--all` 全 PASS 为验收。
**一次性端点/协议考古脚本写 `.state/`**（已 gitignore，不入库）；**规范化、可复用的测速脚本入 `scripts/bench/`**（规则见 `docs/evidence/SPEED-TEST-SOP.md`），含凭据脚本与原始日志仍禁止入库；Makefile 的 `install` / `publish` 是上游 PyPI 遗留，勿执行。

## 3. 关键不变量（违反会静默破坏解析链或行为契约）

- **Cookie 与第三方解析链互斥**：musicdl 源客户端一旦带 Cookie，第三方解析链 `_parsewiththirdpartapis` 直接返回空结果 → 酷我 / QQ 走**零 Cookie** 官方匿名端点；酷狗反向：`kugou-api` 容器必须自带概念版账户 Cookie 才出链接。缘由见 `docs/plan/KUWO-QQ-API-SERVER-PLAN.md`「关键洞察：by-id 快路径几乎零成本实现」节。
- **二段式**：API 搜索只发单次元数据请求（`SourceAdapter.search_items`）；直链解析只发生在按 id 调 `/song/url` 时；整条 API 路径绕开 `client.search()`。
- **音质封顶且如实**：无损档开关 `ENABLE_LOSSLESS`（生产 true；插件场景封顶 320k）；响应永远返回**实测**的 `ext` / `bitrate_kbps` / `size_bytes`。
- **并发模型**：阻塞调用一律经 `asyncio.to_thread` + 每源信号量 + 硬超时（`SourceAdapter.run`）；进程内 TTL 缓存一致性依赖 `workers=1`。

## 4. 新增一个解析源（adapter）

1. 写 `server/adapters/<key>.py`：继承 `SourceAdapter`，实现 `_build_client()`（优先复用 `musicdl/modules/sources/` 现成客户端类；走第三方链的源须零 Cookie）、`_search_raw()`、`item_from_raw()`、`song_url()`。
2. 注册一处：`server/adapters/__init__.py` 的 `ADAPTER_CLASSES`（`config.SOURCES` 由它派生）。
3. `server/tests/test_smoke.py` 补该源检查项。
4. 文档三处：`docs/reference/API-REFERENCE.md` 补源与接口说明；新引入的上游端点登记进 `docs/evidence/MUSIC-SOURCES-REGISTRY.md`；有取舍决策时记入 `docs/plan/KUWO-QQ-API-SERVER-PLAN.md` 或新开 ADR。
5. 起服务 → 冒烟全 PASS → conventional commits 提交。

## 5. 任务路由（命中先读，再动手）

| 场景 | 先读 |
|---|---|
| 改任何路由语义 / 认证 / 响应包裹 | `docs/reference/API-REFERENCE.md` |
| 改配置 / 部署 / 环境变量 | `server/README.md` |
| 改任何 QUALITY 映射 / 新增档位 | `docs/reference/QUALITY-MATRIX.md` |
| 探测端点 / 凭证存活 | `docs/evidence/MUSIC-SOURCES-REGISTRY.md` |
| 想知道「为什么这么设计」 | `docs/plan/KUWO-QQ-API-SERVER-PLAN.md` |
| 许可 / 分发 / 合规 | `repos: open-xiaoai/docs/plan/pending-followups/closed-md-202611.md` §许可澄清（2026-10-30 定案） |
| 上游发版 / 例行同步 | `docs/plan/UPSTREAM-SYNC-SOP.md` |
| 测速 / 端点状态复核 | `docs/evidence/SPEED-TEST-SOP.md`、`scripts/bench/README.md` |
| 改 webgui | `examples/musicdlwebgui/README.md` |
| 规划 API 消费方 / 服务强化 | `dev: docs/projects/MUSICDL/music-ecosystem-roadmap.md` |
| 查「还剩什么 / 在等什么」 | `repos: open-xiaoai/docs/plan/pending-followups.md` MD 区（本仓已完成项已迁出） |
| 改 API 契约 / 新增源时检查消费方 | `repos: songloft/`（kwqq 音源插件在 `repos: songloft/plugins/src/kwqq/`） |

文档索引：`docs/README.md`（自研 vs 上游归属在此判定）；新增 / 改名 / 迁移文档同批更新索引。
文档门禁：`bash scripts/run-doc-checks.sh`；三区门禁：`bash /mnt/d/_work/repos/dual-pc-infra/check/doc-consistency-check.wsl.sh`。

## 6. 硬红线（机制管不到的部分）

**部署唯一权威（2026-11-21 用户定）**
1. **代码库是唯一权威**：NAS 的 compose 形态以 `deploy/docker-compose.yml` 为准；NAS 出现仓库没有的配置行 = 漂移 → 先回写仓库再部署。
2. **部署前必须跑 preflight**：`bash deploy/preflight.sh`（漂移 + 必填 `.env` 键检查），非零即中止。
3. **凭据只以 `.env` 的值存在于 NAS**（键名登记在 `deploy/.env.example`），值永不入库、不入聊天。

**其他**
- 真实凭证 / Cookie / token 不进 git、不进聊天记录。
- 一次性端点/协议考古实验落 `.state/`（不入库）；规范化测速脚本在 `scripts/bench/`；真实凭证/Cookie/token 与原始测速输出不入库、不进聊天。
- 他人的未提交现场不混入自己的 commit；按文件精确 `git add`；落盘 → commit → push → 开 PR 四级独立授权。
- 不得引用 `dev: handoff/` 下任何文件。
