# Spec pointer: 统一音乐库（musicdl / kwqq-api）

唯一跨项目主 spec：[open-xiaoai `.scratch/unified-music-library/spec.md`](../../../open-xiaoai/.scratch/unified-music-library/spec.md)。
架构裁决：`dev: docs/projects/ecosystem/plan/unified-music-library-architecture-20261219.md`。

本文件不复制需求或契约。musicdl / kwqq-api 负责：四平台（酷狗/网易云/酷我/QQ）同名歌手+同名歌曲的规范化精确匹配、320k MP3 元数据筛选与下载后复验、候选依次回退、全失败明确语义；musicdl WebGUI 接入统一选源并默认落 `staging/musicdl`（暂存名含平台、写基础标签、outbox 只通知整理器）。不负责曲库索引、整理、待入库与托管票据。Songloft 负责库权威与整理入库；bridge 负责语音本地优先与托管播放编排；Lyrion 保持只读 `/music/lossless`。

## 本地依赖图

- K-01 四平台同名匹配 320k 选源与校验下载：无本地阻塞。
- K-02 WebGUI 接入统一选源与 staging 落点：Blocked by K-01。

每张 ticket 使用 `Status: ready-for-agent`。外部依赖（Songloft 的整理/入库调用）只阻塞联调／发布。部署、真实上游与提交推送分别授权。
