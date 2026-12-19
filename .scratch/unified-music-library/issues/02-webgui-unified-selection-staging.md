# K-02: WebGUI 接入统一选源与 staging 落点

**What to build:** musicdl WebGUI 手动下载接入统一四平台选源与校验下载（K-01），默认落 `staging/musicdl`，暂存文件名按“歌手 - 歌名 - 专辑 - 平台”生成并写入基础标签 title/artist/album；下载完成 outbox 只通知整理器，不再直接触发曲库扫描入库，不直接写库根。

**Blocked by:** K-01 四平台同名匹配 320k 选源与校验下载

**Status:** ready-for-agent

- [ ] 默认下载目录为 `staging/musicdl`，暂存命名包含平台且符合“歌手 - 歌名 - 专辑 - 平台”
- [ ] 下载文件写入基础标签 title/artist/album；下载选源自检遵循 K-01 统一选源规则（手动点选平台曲目亦以质量复验为裁决）
- [ ] 下载完成 outbox 只通知整理器入口，不再直接通知 Songloft 扫描入库
- [ ] 原子发布、文件权限与临时目录机制保持；不直接写入 `lossless/` 或 `mp3/`
- [ ] 离线测试覆盖落点、命名、标签、outbox 通知对象与不直写库根
