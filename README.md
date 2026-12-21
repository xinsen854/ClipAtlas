<h1 align="center"><img src="frontend/src/assets/clipatlas.svg" width="38" alt=""> ClipAtlas</h1>

<p align="center"><strong>用一句话找到镜头，把旁白剪成初稿，只重配不满意的那一镜。</strong><br>
Search your footage by meaning. Cut to a voiceover. Replace one shot without rebuilding the timeline.</p>

<p align="center">
  简体中文 · <a href="README.en.md"><b>English</b></a> ·
  <a href="https://github.com/xinsen854/ClipAtlas/releases/latest">Windows 下载</a> ·
  <a href="CHANGELOG.md">更新日志</a> ·
  <a href="docs/verification/v1.3.0-studio.md">实测记录</a>
</p>

![ClipAtlas Studio 1.3 工作台：从项目素材、旁白和当前粗剪进入审片](docs/screenshots/v1.3.0/workbench.webp)

**ClipAtlas 是给剪辑师和内容团队用的本地优先 AI 视频工作台。** 它把硬盘里的视频按镜头和连续段落建立索引。你可以按画面、对白或屏幕文字找到原片里的几秒钟，把这些片段排上时间线，再交给剪映或支持 OpenTimelineIO 的工具继续剪。

> **Windows 下载**　打开[最新正式版](https://github.com/xinsen854/ClipAtlas/releases/latest)，剪辑主机选 `ClipAtlasSetup-v版本号.exe`，只需在局域网查素材的电脑选 `ClipAtlasSearchSetup.exe`。两个安装包不必都装。

## 只换第 2 镜，另外 3 镜不动

旁白说「切换到绿色背景」，粗剪却沿用了上一镜的蓝色画面。打开 **剪辑草稿 → 只看待确认**，选中第 2 镜，点 **重配本镜**。下面是同一份 12 秒示例草稿，播放头都在 00:03。

| 重配前 · 原素材兜底 | 重配后 · 绿色画面 |
| :---: | :---: |
| [![第 2 镜为蓝色，右侧已有绿色候选](docs/screenshots/v1.3.0/review.webp)](docs/screenshots/v1.3.0/review.webp) | [![第 2 镜换成绿色，时间线仍为 12 秒](docs/screenshots/v1.3.0/rematch.webp)](docs/screenshots/v1.3.0/rematch.webp) |

- **先审需要判断的镜头。** 侧栏标出缺少素材、兜底、复用、通用、弱匹配和刚重配的镜头。它们是复核提示，不是模型对错判决。
- **保留节奏。** 局部重配从已有 S / A / B 候选中挑选时长足够、源区间不冲突的片段，不再调用模型。跨旁白边界或没有合适候选时，保留原镜头。
- **锁住已经定稿的部分。** 点击「确认并锁定」再保存。只看待确认时会自动跳到下一镜；也可以批量重配剩余项、整批撤销。锁定随当前草稿保存，不会继承到新建草稿。

[查看保存并重新打开后的锁定状态](docs/screenshots/v1.3.0/locked.webp) · [查看导出的镜头顺序和时长校验](docs/verification/v1.3.0-studio.md)

## 从素材出发，或者从文案出发

| 你手里有什么 | 在哪里开始 | 得到什么 |
| --- | --- | --- |
| 一盘拍完但没整理的素材 | **素材库 → 素材搜索** | 按画面、语音转写、屏幕文字和标注搜索。看到命中依据、源文件和时间段，直接播放验证。 |
| 素材齐了，故事还没定 | **自动编导** | 从已索引片段梳理故事方向和节点，先核对素材证据，再生成粗剪。 |
| 定稿文案、真人旁白或 AI 配音 | **文案与旁白** | 按旁白节奏拆分画面需求，匹配候选、安排入点与出点，形成可编辑时间线。 |
| 已有粗剪，想交给剪辑师 | **剪辑草稿** | 替换、裁切、拆分、调整效果，导出剪映草稿或 OTIO 时间线。导出的是工程，不是压平的视频。 |

<details>
<summary><b>索引里有什么？展开看 14 层素材理解和真实项目示例</b></summary>

| 层级 | 索引内容 | 剪辑时能回答的问题 |
| --- | --- | --- |
| 01–03 | 媒体元数据、镜头边界、代表帧 | 这段素材从哪一帧开始，能用多久？ |
| 04–08 | 画面描述、主体、动作、环境、氛围 | 谁在什么地方做什么，画面气氛是否合适？ |
| 09–10 | 屏幕文字 OCR、语音转写 ASR | 这句话是说出来的，还是写在屏幕上的？ |
| 11–14 | 镜头语义、连续段落、多模态向量、时间关系 | 相邻镜头是不是同一事件？片段够不够长？ |

这是 14 个能力维度，并不意味着每条视频都要调用 14 次模型。实际索引取决于素材、启用的阶段与服务。人工校正会进入后续检索；跨语言语义检索需要支持相应语言的嵌入模型。

**真实素材案例（v1.2.0 历史界面）**：[画面命中](docs/screenshots/v1.2.0/search-evidence.webp) · [语音检索](docs/screenshots/v1.2.0/search-speech.webp) · [自动编导](docs/screenshots/v1.2.0/ai-director.webp) · [文案与旁白](docs/screenshots/v1.2.0/script-voiceover.webp) · [局域网只读搜索](docs/screenshots/v1.2.0/lan-search.webp)

</details>

## 不填 API Key，先试一次搜索

1. 打开[首次使用页面](docs/screenshots/v1.3.0/welcome.webp)，点击 **导入示例并开始试用**。
2. 在 **本地标注（免 Key）** 中搜 `白色方块`，会命中红底和蓝底两条短片。换成 `绿色`，只剩一条。
3. 看「为什么命中」里的高亮，再点 **播放命中片段**，核对原视频。

![本地标注搜索：白色方块命中两条短片，结果卡显示标注、高亮、缩略图和时间段](docs/screenshots/v1.3.0/search.webp)

示例使用三条内置原创短片和预置人工标注，不消耗模型额度。上面的四镜审片草稿是单独准备的测试用例，导入示例不会自动创建它。

**接入自己的素材。** 新建项目，添加本地素材目录。需要云端解析时，在设置中填写与地域匹配的百炼 / DashScope 服务地址和密钥，验证、保存并重启。开启局域网共享后，团队可通过配套客户端只读搜索和预览，不用复制整库。

**本地优先不等于全程离线。** 项目、索引和草稿默认保存在本机。验证密钥及启用云端分析、编导或配音可能产生费用，并向服务商发送所需的帧、音视频片段或文本。升级前请退出程序并备份 `data` 目录。

**Windows 密钥保护（1.3 起）**　主程序首次读取旧配置时，会用当前 Windows 账户的 DPAPI 加密保存在 `data/config/settings.json` 中的 API Key。加密并回读校验成功后才替换文件。换机、换账户或回退旧版前，请确保能重新获取密钥；旧版不能读取新格式。环境变量、历史备份和其他目录不会被改写。非 Windows 源码版不使用 DPAPI，建议通过环境变量配置。

## 从源码运行

准备 Python 3.12+、Node.js 22、npm，并确保 `ffmpeg` 和 `ffprobe` 在 PATH 中。以下为 Windows PowerShell 命令：

```powershell
git clone https://github.com/xinsen854/ClipAtlas.git
cd ClipAtlas
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,video-embedding]"
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\clipatlas.exe
```

浏览器未自动打开时，访问 [127.0.0.1:8000](http://127.0.0.1:8000)。开发栈：FastAPI、SQLite、React、TypeScript、FFmpeg、OpenTimelineIO。

<details>
<summary>本地回归命令</summary>

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests modules/finecut/tests
npm --prefix frontend run test:run
```

</details>

[贡献指南](CONTRIBUTING.md) · [报告问题](https://github.com/xinsen854/ClipAtlas/issues) · [AGPL-3.0-or-later](LICENSE) · [商业授权](COMMERCIAL_LICENSE.md) · [第三方声明](THIRD_PARTY_NOTICES.md)
