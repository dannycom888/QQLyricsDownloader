# QQ歌词下载 · 电脑版（Desktop）构建报告

构建日期：2026-12-10 ｜ 规格：~/workspace/lddc-feasibility/V1_SPEC.md（与安卓 v1.0.0 同功能）
触发：用户 2026-12-10「也做个电脑版」

## 产物

- 源码：`desktop/`（本目录），已提交推送到仓库 `dannycom888/QQLyricsDownloader` 的 main。
- 结构：
  - `qqlyrics_desktop/` 核心包：`tripledes.py`（LDDC 原实现，仅把 diskcache
    换成标准库 lru_cache）、`qrc_decrypt.py`、`qrc_parser.py`、`cleaner.py`、
    `convert.py`、`timefmt.py`、`filename_parser.py`、`duration.py`、
    `qq_api.py`、`processor.py`、`pipeline.py`、`gui.py`（Tkinter 中文界面）、
    `assets/app.ico` + `app.png`（定稿图标 v3）。
  - `app.py` 入口；`run.bat` 源码运行快捷方式；`requirements.txt`；
    `qqlyrics_desktop.spec`（PyInstaller）；`tests/`（单元/金标准/端到端）。
- 图标：按用户定稿样图 `icon-sample/icon_sample_v3.png` 生成多尺寸 .ico
  （16/24/32/48/64/128/256，共 39,980 字节），同时用于 Tkinter 窗口图标
  （iconbitmap + iconphoto）和 PyInstaller exe 图标（spec 的 icon=）。

## 功能（与安卓 v1.0.0 一致，铁律全保留）

- 只有 QQ 一个源，**无 LRCLIB**；QQ 无逐字 QRC → 「没找到」，不拿逐行凑数。
- 只认文件名（第一个连字符拆分、容忍缺空格、忽略标签）；时长门 ≤5s；
  末字复核 ≥80%，否则「时长存疑」；署名行中英文一律删、英文歌另删中文
  翻译行、标题行保留；增强 LRC 格式与歌库逐字一致。
- 只写输出文件夹（默认名 QQLyrics，镜像分类子文件夹、同名），**从不写歌库**；
  输出已存在自动跳过（续跑）；批量可暂停/继续/取消带进度；三类清单
  自动导出到输出根目录 `结果清单.txt`，也可手动导出。
- 单首详情：候选列表（标题/歌手/专辑/时长/差值/是否过门）+ 手动搜索 +
  选任意候选重新下载。

## 关键实现决定

- **时间戳取整**：用 LDDC 原 `ms2roundedtime` 语义（Python round，
  银行家舍入）——与可行性样品逐字节一致；安卓版用的 Math.round（四舍五入）
  在恰好 .5 的 10ms 边界上会差 10ms，桌面版按 LDDC 原版对齐。
- **MP3 时长**：mutagen 优先（exe 打包带上）→ 标准库 MPEG 帧头遍历 →
  ffprobe。帧头遍历与 ffprobe 在 5 首测试歌上误差 ≤0.08s。
- **网络传输**：优先 httpx（HTTP/2，与 LDDC 一致），urllib 兜底。
  实测（本机代理出口）：musicu POST 单次成功率 urllib 2/10（响应被截断
  IncompleteRead）、httpx 10/10，故把 httpx 列为正式依赖；另有 5 次重试
  兜底。GUI 与其余核心仍为标准库（Tkinter）。

## 测试结果（真实数字）

- 单元 + 金标准：**32 个测试全过**（`python -m unittest discover`，1.7s）：
  文件名解析 7、时间格式 3（含银行家舍入边界）、时长门/候选选择 4、
  末字复核 4（含陈楚生 249.24/325.90 判存疑）、清洗 6、转换/校验 4、
  报告三类 1、时长帧解析 vs ffprobe 1（5 首歌）、QRC 金标准 3
  （解密与金标准 XML 逐字节一致；全管线 = 金标准 LRC 去掉 3 行署名）。
- 联网端到端（QQ_E2E=1，共 33 个测试全过）：5 首可行性歌曲与 2026-11-17
  可行性结果**逐项一致**（详见 tests/e2e_results.json）：
  - 任贤齐 - 心太软：逐字成功，Δ3.01s，末字 335.67s
  - 刘德华 - 忘情水：逐字成功，Δ1.67s，末字 242.17s
  - 周杰伦 - 告白气球：逐字成功，Δ0.15s，末字 205.90s
  - 张宇 -雨一直下：逐字成功，Δ3.29s，末字 245.82s
  - 陈楚生 - 有没有人告诉你：**时长存疑**，Δ0.90s，末字 249.24s / 325.90s
  - 5 首输出与可行性样品逐行一致（仅按现行规则删署名行；张宇标题行按
    规格规范化为「张宇 - 雨一直下」）。
- 续跑验证：输出已存在时两首抽测歌均正确标记「已跳过（输出已有）」，
  不重复下载、不产生结果条目。
- GUI：Xvfb 下可正常创建窗口（标题「QQ歌词下载」）；PyInstaller 本地
  （Linux）冒烟打包成功，单文件产物 15,054,752 字节，Xvfb 下可启动运行。

## Windows exe 怎么产出

- GitHub Actions workflow：`.github/workflows/desktop-windows.yml`
  （windows-latest，Python 3.12）：装 requirements → 跑无网络测试 →
  PyInstaller 按 spec 打包 → 上传 artifact `QQLyricsDownloader-windows`。
- **状态：见仓库 Actions 运行记录**（本报告提交后触发 workflow_dispatch，
  结果在下方「发布状态」补充）。artifact 不是 GitHub Release；
  按指示**未建桌面版 Release**（等图标/发布安排确定后再说）。

## 发布状态

- 源码已 commit 并 push 到 main（首个提交 68aa6b0；仅 desktop/ 与
  .github/，未动安卓侧未提交的图标改动）。
- Windows workflow：**已跑通并核验**（2026-12-10）：
  - push 触发 run 48712679266：success（1m04s）
  - workflow_dispatch run 48712696292：success（1m19s），含 Windows 上
    单元+金标准测试、PyInstaller 打包、artifact 上传全部 ✓
  - artifact `QQLyricsDownloader-windows`（zip 14,353,197 字节）已下载
    核验：内含 `QQLyricsDownloader.exe` 14,630,893 字节，PE/MZ 头正确。
  - 下载页：https://github.com/dannycom888/QQLyricsDownloader/actions/runs/48712696292
  - **未建 GitHub Release**（按指示，桌面版发布另行安排）。

## 未验边界

- Windows 真机（窗口图标、exe 图标、中文路径、杀软误报）需在 Windows
  机器上实测；本地只能做 Linux 冒烟打包，exe 本体以 Actions 产物为准。
- 1,092 首全库批量未跑（只跑了可行性 5 首 + 380 首文件夹扫描解析）。
