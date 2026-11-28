# QQ歌词下载（QQ Lyrics Downloader）v1.0.0 · 构建报告

构建日期：2026-11-28 ｜ 规格：~/workspace/lddc-feasibility/V1_SPEC.md（含 2026-11-28 LRCLIB 取消修订）

## 产物（已核验）

- APK：`QQLyricsDownloader-1.0.0.apk`，**7,925,658 字节**
- SHA-256：`72995fded01531e3b819c1033556fed17a0a7ed3fd812bbbda6d37422a74799e`
- 包名 `com.dannycom888.qqlyrics`，versionName/Code **1.0.0 / 1**，min/target/compileSdk 26/36/36（aapt 核验）
- 显示名：「QQ歌词下载」
- 权限：**INTERNET** + ACCESS_NETWORK_STATE（aapt 核验；本 App 按规格带 INTERNET，是全线唯一例外）
- 签名：apksigner verify 通过，证书 SHA-256
  `1336ee0aefc229c3f0e6c025060ec0267825dbfc83f8799c3981dd74ea2befcc`，
  与 LrcEditor / MySing / MyLRC Auto 同一把共享 keystore；keystore.properties 已 gitignore，未进 Git

## 功能（按规格 v1）

- SAF 选歌库文件夹 → 递归扫描 MP3、MediaMetadataRetriever 读真实时长、**只认文件名**
  （第一个破折号拆分、兼容无空格变体、忽略标签）；SAF 选单独输出文件夹（默认名 QQLyrics）
- 批量：QQ 网页经典搜索 `client_search_cp`（不用 Lite 接口，避开海外 code 2001 过滤）→
  **时长门 ≤5s** → musicu GetPlayLyricInfo 取加密 QRC → 解密 → 转增强 LRC
  （`[mm:ss.xx]` + 行内 `<mm:ss.xx>`，首行 `[00:00.00]歌手 - 歌名`，UTF-8）
- 清洗：剔除 QRC 重复标题头行；词/曲/编曲等署名行中英文一律删；英文歌另删中文翻译行；标题行保留
- **末字复核**：歌词结束时间 < MP3 时长 80% → 「时长存疑」，文件照常写出、清单单列
- **只有 QQ 一个源**（按用户 2026-11-28 定，不接 LRCLIB）：QQ 无合格逐字版一律「没找到」，
  不拿逐行版凑数
- 输出只写输出文件夹（镜像歌库相对目录结构、文件名 = MP3 同名），**从不写歌库**；
  已有输出自动跳过（断点续跑）；批量可暂停/继续/取消并显示进度
- 单首详情：候选列表（标题/歌手/专辑/时长/差值 + 是否过时长门）、手动改关键词搜索、点选候选重下
- 结果**三类**清单（逐字成功 / 没找到 / 时长存疑待人工确认），可导出 .txt 到输出文件夹根目录

## 关键技术点

- **QRC 解密不是标准 Triple-DES**：实测平台 DESede 与 OpenSSL des-ede3 对同一密文
  都解不出 zlib 流。已按 LDDC 的 tripledes.py **逐位移植**到 Kotlin（TripleDes.kt），
  金标准测试证明与 LDDC 输出逐字节一致。
- 搜索走经典接口的原因与证据见可行性报告 ~/workspace/lddc-feasibility/REPORT.md。

## 测试

**24 个单元测试，0 失败 / 0 错误 / 0 跳过**（testDebugUnitTest，XML 汇总核对）：

- FilenameParserTest 6：标准/无空格/首破折号/无破折号/中文往返
- LyricsConvertTest 9：时长门（含 5.0 边界、64.9s 拒绝）、候选选择、末字 80%
  （含陈楚生 249.24/325.90 判存疑）、格式转换、QRC 头行剔除
- LyricsCleanerTest 5：中文署名行删、英文署名+翻译行删、中文正文保留
- QrcGoldenTest 3：解密与金标准 XML 逐字节一致；解密→解析→清洗→转换与金标准 .lrc
  对拍——**预期差异已确认**：金标准生成于署名行清洗规则之前，含 3 行署名
  （词/曲/编曲），App 按现行规则删去，其余 60 行逐行一致
- ReportTest 1：三类清单、存疑标「（存疑）」、报告中无其他来源字样

## GitHub

- 仓库：https://github.com/dannycom888/QQLyricsDownloader （public）
- Release：https://github.com/dannycom888/QQLyricsDownloader/releases/tag/v1.0.0
  资产 `QQLyricsDownloader-1.0.0.apk`（7,925,658 字节）

## 未验边界

- 真机（Note10+）上的 SAF 选文件夹、批量实跑与 MySing 实唱验收需装机实测；
  本次在 VM 内以金标准夹具证明了核心管线（搜索接口与取词参数与可行性验证同一套，
  可行性阶段已在真实网络端到端跑通 5 首）。
- 酷狗/网易云按规格放 v1.1，本版不含。
