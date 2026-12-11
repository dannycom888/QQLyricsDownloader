# QQ歌词下载 · 电脑版（Windows Desktop）

安卓版「QQ歌词下载」的电脑版，功能与安卓 v1.0.0 相同：从 QQ 音乐下载
**真逐字歌词**，转成与歌库一致的增强 LRC（`[mm:ss.xx]` + 行内逐字
`<mm:ss.xx>`），给 MySing / MyLRC Auto 用。

## 用法

1. 选**歌库文件夹**（自动递归扫描 MP3，只认文件名、读真实时长）
2. 选**输出文件夹**（默认在歌库旁新建 `QQLyrics`）——歌词只写这里，
   **原歌库不覆盖、不改动**，输出按歌库的分类子文件夹镜像、文件名同名
3. 点「开始批量下载」：自动匹配 → 时长核对（差 ≤5 秒才认同版本）→
   下载解密 → 转增强 LRC；可暂停/继续/取消；已下载过的自动跳过（续跑）
4. 结果分三类：**逐字成功 / 没找到 / 时长存疑待人工确认**，
   清单自动导出到输出文件夹根目录的 `结果清单.txt`
5. 选中任意一首可看候选列表（带时长差和是否过门），也能手动搜索、
   选任意候选重新下载

只有 QQ 一个源（不接 LRCLIB）；QQ 没有逐字版就报「没找到」，不拿逐行版凑数。
署名行（词/曲/编曲等）中英文一律删，英文歌另删中文翻译行，标题行保留。

## 运行（源码）

需要 Python 3.10+：

```
pip install -r requirements.txt
python app.py
```

或双击 `run.bat`。

## Windows exe

由 GitHub Actions 构建（`.github/workflows/desktop-windows.yml`，
PyInstaller 打包 `qqlyrics_desktop.spec`），产物是 Actions 的 artifact
`QQLyricsDownloader-windows`，不是 GitHub Release。

## 技术说明

- 核心管线是安卓版 Kotlin 核心的 Python 移植；QRC 解密用 LDDC 的
  tripledes 实现（GPL-3.0，见仓库根目录 LICENSE 与源码头注释）。
- 搜索走 QQ 网页经典接口 `client_search_cp`（Lite 接口在海外会话下
  返回空结果）；歌词走 musicu `GetPlayLyricInfo` + QRC 解密，匿名、
  不登录、不要 VIP。
- 网络传输优先 httpx（HTTP/2，与 LDDC 一致；实测比标准库 urllib over
  HTTP/1.1 可靠得多），urllib 作为无 httpx 时的兜底。
- MP3 时长：mutagen 优先，其次标准库帧头解析，最后 ffprobe。

## 测试

```
python -m unittest discover -s tests -v          # 单元 + 金标准（无网络）
QQ_E2E=1 python -m unittest tests.test_pipeline_e2e -v   # 联网端到端（5 首可行性歌曲）
python tests/run_e2e.py                          # 同上，输出 e2e_results.json
```
