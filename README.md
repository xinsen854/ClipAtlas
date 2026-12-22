<h1 align="center"><img src="frontend/src/assets/clipatlas.svg" width="40" alt=""> ClipAtlas Studio</h1>

<p align="center"><strong>从整盘素材里找到那几秒，把它剪进可以继续改的时间线。</strong></p>

<p align="center">
  <a href="https://github.com/xinsen854/ClipAtlas/releases/latest"><b>下载 Windows 版 v1.3.1</b></a> ·
  <a href="docs/guide.md">使用教程</a> ·
  <a href="docs/guide.md#lan">局域网部署</a> ·
  <a href="docs/verification/v1.3.0-studio.md">实测记录</a> ·
  <a href="README.en.md">English</a>
</p>

![ClipAtlas Studio 1.3 工作台：运河之夜项目的三段素材、旁白和当前粗剪](docs/screenshots/v1.3.0/tour/home.webp)

**ClipAtlas 是给剪辑师和内容团队用的本地优先 AI 视频工作台。** 从一段画面、一篇文案或一条旁白开始，找到原片里的对应镜头，做出粗剪，再把可编辑工程交给剪辑师。

第一次体验？[不用 API Key 试搜一次](docs/guide.md#demo) · [直接看换镜动图](#review) · [看团队怎么共用素材库](#lan)

## 01　把长视频变成能搜的镜头

导入素材目录，按镜头查看人物、动作、环境、对白和屏幕文字。**14 层解析**从镜头边界延伸到连续段落；标注有误可以手动改，换个项目也能复用已有索引。

<details>
<summary>查看 14 层解析进度，哪些已完成、哪些没启用？</summary>

![14 层处理状态示例：本次未启用 OCR、语音转写和多模态语义索引](docs/screenshots/v1.3.0/tour/layers.webp)

图中为预置测试项目的状态。各层按素材和配置启用，可以共享一次分析结果。14 层不等于每条视频调用 14 次模型。

</details>

## 02　记不住文件名？搜「霓虹」

在 **本地标注** 里输入 `霓虹`，命中 `02-Neon.mp4` 的 00:00–00:06。看高亮就知道为什么命中，点播放就能核对原片。还可以切换 **混合召回、5 秒视频向量、30 秒视频向量、深度语义标注**。

![搜索“霓虹”后，结果卡显示缩略图、人工修正标注、时间范围和播放入口](docs/screenshots/v1.3.0/tour/find.webp)

## 03　只有素材？先让 AI 编一个有据可查的故事

在 **自动编导** 里选用默认规则，或上传自己的编导规则。展开故事节点，就能看它引用了哪条素材、哪几秒。比如开场写「桥上对话」，先核对两个人是否真的同框，再定时长和旁白。

![人工示例节点“桥上对话”引用 01-Bridge.mp4 前六秒，计划使用三秒](docs/screenshots/v1.3.0/tour/story.webp)

## 04　已有文案？按旁白节奏出粗剪

粘贴文案，上传真人录音或用 AI 配音，按旁白时长匹配画面。系列内容可以一次导入 **最多 100 篇** Markdown 文案，按编号配对音频，核对后逐条生成草稿。支持横屏、竖屏和方屏。

![批量配对预览：桥上对话、霓虹夜景、机械手臂三篇文案各自匹配同编号 WAV](docs/screenshots/v1.3.0/tour/batch.webp)

<a name="review"></a>

## 05　只换第 2 镜，另外 3 镜不动

字幕已经到了「夜幕降临，霓虹亮起」，画面却还停在桥上。选中 **00:03**，点 **重配本镜 → 确认并锁定 → 保存**。重新打开，第二镜仍是霓虹夜景，整条片子仍是 12 秒。

![实机操作动图：同一位置从桥上交谈切换到霓虹街景，保存重开后仍锁定](docs/screenshots/v1.3.0/tour/review.gif)

局部重配只用已有候选，不再调用模型。没有合适的片段就保留原镜头。[查看保存后的时间线](docs/screenshots/v1.3.0/tour/saved.webp)

## 06　交付工程，保留剪辑空间

导出 **剪映便携草稿** 或 **OpenTimelineIO（OTIO）时间线**，让下一位剪辑师接着改。下面这份剪映草稿回读出 **4 个视频片段、4 条字幕、1 条音轨**，每句字幕都对齐对应的 3 秒镜头。

![根据剪映草稿文件绘制的时间线：桥上、霓虹、机械、桥上；非剪映客户端截图](docs/screenshots/v1.3.0/tour/timeline.webp)

*图为导出文件回读结果，不是剪映客户端截图。另见 [613.980 秒本地视频和 1 小时合成视频的导出验证](docs/verification/v1.3.0-studio.md)。*

<a name="lan"></a>

## 07　一台电脑建库，整组人都能搜

剪辑主机负责解析，共享端在后台提供只读查询。同事可以跨项目找镜头、预览命中片段，不用复制整套索引。手里已有原片？扫描本地目录，按文件大小和抽样内容匹配副本。

![剪辑主机管理标注，共享端读取标注库，同事用搜索客户端找镜头和本机副本](docs/screenshots/v1.3.0/tour/network.webp)

**实测：** 客户端搜 `桥上`，匹配到另一目录下的原片副本并在本机播放。[查看客户端结果](docs/screenshots/v1.3.0/tour/lan.webp) · [主机与同事分别装什么？](docs/guide.md#lan)

![客户端播放匹配到的本地副本：两人在桥上交谈](docs/screenshots/v1.3.0/tour/localPlay.webp)

## 08　项目放本地，云服务按需开

项目、索引和草稿默认保存在本机。缓存可以迁盘，迁移前会备份数据库。Windows 版用当前账户的 **DPAPI** 保护已保存的 API Key。启用云端分析、编导或配音时，可能发送所需的素材片段或文本并产生费用。

[模型配置与换机说明](docs/guide.md#settings) · [从源码运行](docs/guide.md#source) · [更新日志](CHANGELOG.md)

---

演示素材：[《Tears of Steel》](THIRD_PARTY_NOTICES.md) © Blender Foundation，CC BY 3.0。实机截图使用人工准备的标注、故事节点和候选镜头；局域网测试采用同机回环。[测试范围与限制](docs/verification/v1.3.0-studio.md)

[贡献指南](CONTRIBUTING.md) · [报告问题](https://github.com/xinsen854/ClipAtlas/issues) · [AGPL-3.0-or-later](LICENSE) · [商业授权](COMMERCIAL_LICENSE.md) · [第三方声明](THIRD_PARTY_NOTICES.md)
