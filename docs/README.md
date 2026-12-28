# docs/ 全局索引

> **分级**：L2 索引（本目录唯一全局索引）｜**状态**：现行｜**更新**：2026-12-23
> 本目录**只放两类内容**：**上游官方文档**（readthedocs 构建，见 `index.rst`，**不改、常拉取**）与**本仓自研工作文档**（按主题分设在子目录，不入 sphinx 构建）。
> 上游文档保持原始命名与目录位置，本地零改动；自研文档按主题收拢到 `reference/` `plan/` `evidence/` `adr/` `archive/`。分级口径见 `dev: docs/doc-discipline.md`。
> **新增 / 改名 / 迁移自研文档 → 同批更新本索引**；无 pointer 触达 = 不存在。条目 = 一句话定位（≤60 字）+ 状态；细节回正文读。

## 1. 自研文档（按主题分设）

### 1.1 权威契约 `reference/`

| 文档 | 定位 | 状态 |
|---|---|---|
| [reference/API-REFERENCE.md](reference/API-REFERENCE.md) | 对外接口契约：认证、响应包裹语义、各源能力、配置运维 | L1 权威 · v1.23（含 v2 托管播放 + 统一 320k 选源） |
| [reference/QUALITY-MATRIX.md](reference/QUALITY-MATRIX.md) | 四平台 + 咪咕/千千全部音质档位总册（命名 / 私有参数 / 实测规格） | L1 权威 · 改 QUALITY 映射时同步更新 |

### 1.2 计划与 SOP `plan/`

| 文档 | 定位 | 状态 |
|---|---|---|
| [plan/KUWO-QQ-API-SERVER-PLAN.md](plan/KUWO-QQ-API-SERVER-PLAN.md) | 主计划与设计决策记录（阶段 0-3 执行记录） | L3 计划 · 阶段 4 插件对接未启动 |
| [plan/UPSTREAM-SYNC-SOP.md](plan/UPSTREAM-SYNC-SOP.md) | 上游月度同步 SOP：fetch / 评估 / 合入 / 回推边界 | L1 权威 · 上游发版或每月例行时执行 |

### 1.3 证据 `evidence/`

| 文档 | 定位 | 状态 |
|---|---|---|
| [evidence/MUSIC-SOURCES-REGISTRY.md](evidence/MUSIC-SOURCES-REGISTRY.md) | kwqq-api 所用端点与凭证唯一权威列表（库内置 / 自行添加） | L1 权威 · 只写现状，无明文凭证 |
| [evidence/KUWO-ZHENPIN-PROBE.md](evidence/KUWO-ZHENPIN-PROBE.md) | 酷我臻品匿名直出探测报告（mflac/kmgg 免会员免 Cookie） | L5 证据 · 2026-11-10 匿名 curl 复测 |
| [evidence/SPEED-TEST-SOP.md](evidence/SPEED-TEST-SOP.md) | 测速与端点状态复核 SOP：service/media/parsers 口径、基线对比、调度结论 | L1 流程 · 现行 |
| `dev: docs/media/music/history/ETC-PLUGINS-ANALYSIS.md` | 23 个 MusicFree 参考插件深度解析（已迁出本仓至 dev history，附新旧编号映射） | L4 历史 · 跨区指针 |
| [evidence/YUANLI-V1.2.0-PLUGIN-API.md](evidence/YUANLI-V1.2.0-PLUGIN-API.md) | 元力 QQ/KW 插件接口全解（私有 SVIP 中转） | 2026-08-12 复测该中转已失效，不集成 |

### 1.4 决策记录 `adr/`

| 文档 | 定位 | 状态 |
|---|---|---|
| [adr/0001-api-primary-webgui-fallback-frozen.md](adr/0001-api-primary-webgui-fallback-frozen.md) | API 为主定位，webgui 六源库通道冻结为兜底 | L1 权威 · Accepted 2026-10-26 |
| [adr/0002-decrypt-responsibility-consumer-side.md](adr/0002-decrypt-responsibility-consumer-side.md) | master / surround51 加密档解密责任在消费方 | L1 权威 · Accepted 2026-10-26 |
| [adr/0003-quality-module-server-internal.md](adr/0003-quality-module-server-internal.md) | quality module 留在 server 内部，直至第二消费方出现 | L1 权威 · Accepted 2026-10-26 |
| [adr/0004-v2-managed-playback-contract.md](adr/0004-v2-managed-playback-contract.md) | v2 托管播放契约（TrackRef / scoped 凭据 / 严格准入 / 并发） | L1 权威 · Accepted 2026-10-29 |

### 1.5 archive（历史 · 只增不改 · 不得据其判断现状）

| 文档 | 原定位 | 与现行文档的关系 |
|---|---|---|
| [archive/MUSICFREE-API-PLAN.md](archive/MUSICFREE-API-PLAN.md) | 旧版 MusicFree 插件改造计划 v1-v3（`/api/{source}`、5000 端口） | 已被主计划取代；保留第三方解析链 / 音质映射调研结论 |
| [archive/MUSICFREE-API-PLAN-REVIEW.md](archive/MUSICFREE-API-PLAN-REVIEW.md) | 对旧计划的评审（resolve_url 盲点、4 处事实订正） | 结论已整合进旧计划 v3；本篇是论证过程档案 |

> 文档纪律**不在本仓另立**：全局主本 = `dev: docs/doc-discipline.md`；工作区细则从属篇 = `repos: open-xiaoai/docs/agents/doc-discipline.md`（只加严不放宽）。

## 2. 仓内相关目录

- [../scripts/subsonic-poc/README.md](../scripts/subsonic-poc/README.md) — 已归档冻结的 Subsonic 门面 / DLNA 代理 POC
- [../scripts/bench/README.md](../scripts/bench/README.md) — 只读测速/探测套件（service / media / parsers）

## 3. 上游（readthedocs · 勿动 · 常拉取）

`index.rst` toctree 引用的官方文档：`Disclaimer` · `Install` · `Quickstart` · `Clients` · `API` · `Playground` · `Changelog` · `Recommend` · `Author`。
sphinx 构建配套：`index.rst` · `conf.py` · `make.bat` · `Makefile` · `requirements.txt` · `logo.png` · `pikachu.jpg` · `screenshot/`。

**注意区分**：`API.md`（上游 · 核心库 API）与 `reference/API-REFERENCE.md`（自研 · kw-qq-music-api 服务契约）**不是同一份文档**。

## 4. 文档间关系速记

```
archive/MUSICFREE-API-PLAN-REVIEW.md ──评审──▶ archive/MUSICFREE-API-PLAN.md（v3 已整合）
                                                  │ 旧设计（未执行，被取代）
                                                  ▼
                                   plan/KUWO-QQ-API-SERVER-PLAN.md（L3 主计划 + 决策记录）
                                                  │ 落地后生成
                                                  ▼
                                   reference/API-REFERENCE.md（L1 现行接口契约）

dev: docs/media/music/history/ETC-PLUGINS-ANALYSIS.md ──端点总表──▶ plan/KUWO-QQ-API-SERVER-PLAN.md 阶段 5.a（已复测集成）
evidence/YUANLI-V1.2.0-PLUGIN-API.md ──情报──▶ 同上（复测失效，仅留档）

reference/QUALITY-MATRIX.md ──音质映射──▶ reference/API-REFERENCE.md 对外 quality 参数
evidence/MUSIC-SOURCES-REGISTRY.md ──端点存活──▶ server/adapters/ 源清单
evidence/KUWO-ZHENPIN-PROBE.md ──臻品探测──▶ reference/QUALITY-MATRIX.md 酷我档位
```

## 术语表

- [../GLOSSARY.md](../GLOSSARY.md) — 仓库术语与领域词汇表
