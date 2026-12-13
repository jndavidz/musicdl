# musicdl 项目指令

> **分级**：L0 指令（仓级权威 · agent 每轮必读）｜**真源**：本文件（仓根）
> **全局规则**：`dev: agent/pi/AGENTS.md`（7 个 agent 共用）｜**文档纪律**：`dev: docs/doc-discipline.md`（全局主本）
> **状态**：现行｜**更新**：2026-12-13
> 路径约定：`ws:` = 本仓根；`dev:` / `repos:` = 全局 AGENTS.md「环境基线」定义的工作区 / 仓库区根。
> 写法：只留「不知道就会做错」的判据与指针。**文档摘要一律回原文档读，不在本文件复述。**
> **上游文档不改**：`docs/` 下 readthedocs 官方文档（`index.rst` toctree 引用的 9 篇 + sphinx 构建配套）属上游，**常拉取、不本地改**；本地改动登记为 fork 分歧并补 ADR。
> 新增 / 改名 / 迁移文档 → 同批更新本文件与 `docs/README.md`；无 pointer 触达 = 不存在。

## 1. 定位与仓库拓扑

`CharlesPikachu/musicdl` 的 fork：纯 Python 音乐下载库。本仓在其上扩展出三件套——**核心库**（`musicdl/`）、**kw-qq-music-api 服务**（`server/`，FastAPI 多源解析 API）、**Web 下载界面**（`examples/musicdlwebgui/`）。

| 分支 | 角色 |
|---|---|
| `api-server` | **唯一开发分支**：`server/`、webgui、`docs/` 与库层增强（kuwo liuyunidc FLAC 解锁、Hi-Fi 过滤、stage-1 base）全在这条线上 |
| `master` | 上游镜像（`upstream` = CharlesPikachu/musicdl，`origin` = jndavidz/musicdl）；历史快照，**落后上游，暂不随上游更新** |
| tag `archive/hifi` | 已归档的前库层增强分支，内容已 100% 并入 `api-server`，勿在其上开发 |

同步上游：在 `api-server` 上 `git fetch upstream && git merge upstream/master`（单分支治理，无中间同步线）。SOP 见 `docs/UPSTREAM-SYNC-SOP.md`。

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
| 离线 | `XDG_STATE_HOME=$PWD/.state .venv/bin/python server/tests/test_offline.py` | 信封 / 鉴权 / 缓存 / 音质表契约 |
| 离线 | `… server/tests/test_contract.py` | v2 TrackRef / 凭据 / 严格播放 profile |
| 离线 | `… server/tests/test_concurrency.py` | 超时 / 容量 / waiter 有界 / 迟到结果 |
| 离线 | `… server/tests/test_resilience.py` | singleflight / 429 冷却 / 受限失效 |
| 离线 | `… examples/musicdlwebgui/tests/test_offline.py` | webgui 身份快照 / 原子发布 / outbox / 鉴权 |
| live | `… server/tests/test_smoke.py http://127.0.0.1:3003` | 默认档 kuwo/qq/migu/qianqian（公网匿名） |
| live | `… server/tests/test_smoke.py http://127.0.0.1:3003 --all` | 追加 kugou/bilibili + passthrough（需 NAS 容器） |

webgui 同构验证：`XDG_STATE_HOME=$PWD/.state uv run python examples/musicdlwebgui/app.py`（3004）起服务后跑 `examples/musicdlwebgui/tests/test_smoke.py http://127.0.0.1:3004`。

**收工判据**：改动组件对应的离线 + live 默认档全 PASS；kugou/bilibili/passthrough 以 NAS 部署后 `--all` 全 PASS 为验收。
**端点 / 协议探测脚本写进 `.state/`**（已 gitignore），不进版本库。
**Makefile 的 `install` / `publish` 是上游 PyPI 发布遗留**：本仓发布形态是 NAS compose 部署（`server/README.md`），twine 上传勿执行。

## 3. 目录地图

| 路径 | 职责 |
|---|---|
| `musicdl/modules/sources/*.py` | 每平台一个客户端类（继承 `BaseMusicClient`）；`musicdl/modules/utils/` 为配套加解密 / 签名工具 |
| `server/` | `app.py` FastAPI 入口与路由 · `adapters/` `SourceAdapter` 包装层 · `config.py` 全部环境变量 · `tests/` 双轨冒烟 |
| `examples/musicdlwebgui/` | Web GUI（3004）；其余 `examples/*` 为**原作者示例**（上游，勿改） |
| `deploy/` | NAS 部署：`docker-compose.yml` · `preflight.sh` · `deploy.sh` · `.env.example` |
| `docs/` | 自研工作文档 + 上游 readthedocs 文档混放，索引与归属见 `docs/README.md` |
| `.state/` | 运行态目录（所有进程以 `XDG_STATE_HOME=$PWD/.state` 启动；探测脚本 / 缓存 / 一次性实验都落这里，已 gitignore） |
| `.scratch/` | 任务层：spec / issues / notes（**只放追踪文档**） |
| `scripts/subsonic-poc/` | **已归档冻结**的 Subsonic 门面 / DLNA 代理 POC（2026-10-28 用户裁决不部署不维护；音流路径已被 Songloft 取代），说明见其 `README.md` |
| 根目录 `dl2*` · `sources_*.json` | 本地实验残留（已 gitignore），非项目代码 |

## 4. 关键不变量

违反以下任何一条会**静默**破坏解析链或行为契约：

- **Cookie 与第三方解析链互斥（事实）**：musicdl 源客户端一旦带 Cookie，第三方解析链 `_parsewiththirdpartapis` 直接返回空结果 → 酷我 / QQ 走**零 Cookie** 官方匿名端点；酷狗**反向**：`kugou-api` 容器必须自带概念版账户 Cookie（cookie-server 注入）才出得来链接。缘由见 `docs/KUWO-QQ-API-SERVER-PLAN.md` §2.2。
- **二段式**：API 搜索只发单次元数据请求（`SourceAdapter.search_items`）；直链解析只发生在按 id 调 `/song/url` 时。整条 API 路径**绕开 `client.search()`**——它会给每条候选逐一解析直链。
- **音质封顶且如实**：无损档开关 `ENABLE_LOSSLESS`（生产 true；插件场景封顶 320k）；响应永远返回**实测**的 `ext` / `bitrate_kbps` / `size_bytes`，降级了就报降级值。
- **并发模型**：阻塞调用一律经 `asyncio.to_thread` + 每源信号量 + 硬超时（即 `SourceAdapter.run`）；进程内 TTL 缓存的一致性依赖 `workers=1`。

## 5. 新增一个解析源（adapter）

1. 写 `server/adapters/<key>.py`：继承 `SourceAdapter`，实现 `_build_client()`（优先复用 `musicdl/modules/sources/` 现成客户端类；走第三方链的源须零 Cookie）、`_search_raw()`、`item_from_raw()`、`song_url()`。
2. 注册一处：`server/adapters/__init__.py` 的 `ADAPTER_CLASSES`（`config.SOURCES` 由它派生）。
3. `server/tests/test_smoke.py` 补该源检查项。
4. 文档三处：`docs/API-REFERENCE.md` 补源与接口说明；新引入的上游端点登记进 `docs/MUSIC-SOURCES-REGISTRY.md`；有取舍决策时记入 `docs/KUWO-QQ-API-SERVER-PLAN.md` 或新开 ADR。
5. 起服务 → 冒烟全 PASS → conventional commits 提交（`feat(server): ...`；历史 scope 见 git log：server / webgui / api / docs）。

## 6. 任务路由（命中先读，再动手）

| 场景 | 先读 |
|---|---|
| 改任何路由语义 / 认证 / 响应包裹 | `docs/API-REFERENCE.md`（认证双层模型；业务未命中 = HTTP 200 + code 403/404，上游故障 = 502/504） |
| 改配置 / 部署 / 环境变量 | `server/README.md`（端点表、环境变量表、架构、NAS 部署与验收命令） |
| 改任何 QUALITY 映射 / 新增档位 | `docs/QUALITY-MATRIX.md`（改完同步更新） |
| 探测端点 / 凭证存活 | `docs/MUSIC-SOURCES-REGISTRY.md`（**每次探测后更新状态列**，新端点追加登记） |
| 想知道「为什么这么设计」 | `docs/KUWO-QQ-API-SERVER-PLAN.md`（设计决策记录），**不要重新发明方案** |
| 许可 / 分发 / 合规 | `docs/LICENSE-REVIEW.md`（工程事实，非法律意见） |
| 上游发版 / 例行同步 | `docs/UPSTREAM-SYNC-SOP.md` |
| 改 webgui | `examples/musicdlwebgui/README.md`（功能矩阵 + 双后端分工） |
| 规划 API 消费方 / 手机端 / 服务强化 | `dev: docs/projects/MUSICDL/music-ecosystem-roadmap.md`（音乐生态路线图 · 本仓责任区四 Track） |
| **查「还剩什么 / 在等什么」** | `repos: open-xiaoai/docs/plan/pending-followups.md` **MD 区**（MD-001…MD-008），详情一条一文件在同目录 `pending-followups/`；本仓 `docs/plan/OPEN-ITEMS.md` 是**墓碑**，勿据其判断现状 |
| 改 API 契约 / 新增源时检查消费方 | `repos: songloft/`（姊妹仓，`songloft-org/songloft` 的 fork）：kwqq 音源插件在 `plugins/src/kwqq/`；需跟随源清单、bilibili 投送限制、migu copyright 回传、quality 路由；NAS 兼容构建见其 `Dockerfile.nas` |

## 7. 硬红线

**部署唯一权威（2026-11-21 用户定）**
1. **代码库是唯一权威**：NAS 的 compose 形态以 `deploy/docker-compose.yml` 为准；NAS 出现仓库没有的配置行 = **漂移** → 先回写仓库再部署；禁止「就地改目标机、长期不回写」。
2. **部署前必须跑 preflight**：`bash deploy/preflight.sh`（漂移 + 必填 `.env` 键检查），非零即中止。
3. **凭据只以 `.env` 的值存在于 NAS**（键名登记在 `deploy/.env.example`），值永不入库、不入聊天。

**其他**
- 真实凭证 / Cookie / token 不进 git、不进聊天记录。
- 端点 / 协议探测脚本与一次性实验落 `.state/`，不入库。
- **他人的未提交现场（进行中的 M/??）不混入自己的 commit** —— 按文件精确 `git add`；落盘 → commit → push → 开 PR 四级独立授权。
- **不得引用 `dev: handoff/` 下任何文件**（该目录不入文档体系，随时删增）。

## 8. 文档体系

| 分区 | 分级 | 说明 |
|---|---|---|
| `docs/API-REFERENCE.md` | L1 权威 | 对外接口契约（**只写现在时，就地改写，不勘误不追加**） |
| `docs/QUALITY-MATRIX.md` · `docs/MUSIC-SOURCES-REGISTRY.md` | L1 权威 | 音质档位总册 · 端点与凭证存活台账（状态列随探测更新） |
| `docs/README.md` | L2 索引 | `docs/` 总索引（自研 vs 上游归属在此判定） |
| `docs/KUWO-QQ-API-SERVER-PLAN.md` | L3 计划 | 设计决策记录与阶段执行记录 |
| `docs/adr/` | L1 权威 | 0001 API 为主 / webgui 冻结兜底 · 0002 解密责任在消费方 · 0003 quality module 留 server · 0004 v2 托管播放契约 |
| `docs/archive/` | L4 历史 | 旧 MusicFree 改造计划与评审、23 个参考插件解析、元力插件接口（**只增不改，不得据其判断现状**） |
| `docs/KUWO-ZHENPIN-PROBE.md` | L5 证据 | 酷我臻品匿名直出探测报告（含复测） |
| `docs/LICENSE-REVIEW.md` | L5 证据 | 许可与分发工程事实 |
| `docs/plan/OPEN-ITEMS.md` | 墓碑 | 已迁出至三仓联合索引，仅留去向指针 |
| `docs/` 上游 readthedocs 9 篇 + sphinx 配套 | 上游 | `Disclaimer / Install / Quickstart / Clients / API / Playground / Changelog / Recommend / Author` + `index.rst` `conf.py` `make.bat` `Makefile` `requirements.txt` 图片：**不改、常拉取** |
| `.scratch/` | 任务层 | spec / issues / notes（全部 git 追踪） |

## 9. Agent skills

- Issue tracker：`.scratch/<feature>/`（`spec.md` + `issues/NN-*.md`），规则见 `docs/agents/issue-tracker.md`
- Domain docs：`GLOSSARY.md` + `docs/adr/`，规则见 `docs/agents/domain.md`
