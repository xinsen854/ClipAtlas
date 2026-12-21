# ClipAtlas Studio 1.3 user guide

[Overview](../README.en.md) · [简体中文](guide.md) · [Try it locally](#demo) · [LAN setup](#lan) · [Settings](#settings) · [Source build](#source)

## Choose an installer

Open **Assets** on the [release page](https://github.com/xinsen854/ClipAtlas/releases/latest). These names are for 1.3.0. Before upgrading, quit the app and back up `data` as well as any media and caches stored elsewhere.

| What will this PC do? | Install |
| --- | --- |
| Index and edit on one PC | `ClipAtlasSetup-v1.3.0.exe` |
| Index footage and share the library | Studio **plus** `ClipAtlasSearchSetup.exe` with the host option |
| Search a teammate’s library | Only `ClipAtlasSearchSetup.exe` in client mode |

<a name="demo"></a>

## Try it without a key

1. On the [welcome screen](screenshots/v1.3.0/welcome.webp), choose **Import samples and try locally**. Click **EN** in the top bar for English.
2. In **Search → Local annotations (no key)**, paste `白色方块` (“white square”). Expect two results. Change it to `绿色` (“green”) for one result.
3. Check the highlighted words under **Why this matched** and play the matching range.

The installer includes three geometric clips with hand-written Chinese labels. The film project on the homepage is a separate demonstration, not part of the sample import.

## Search your own footage

Select or create a project and add a folder in **Library**. [Set up the provider](#settings) first if you plan to use cloud analysis. Inspect the results for an individual file and correct any misleading labels. If a stage is missing, try filling the gaps before reprocessing everything.

| What you remember | Search mode | What to check |
| --- | --- | --- |
| A visual detail, line of dialogue or sign | Hybrid search | Visual, speech (ASR) and on-screen text (OCR) evidence |
| A brief action | Video vector · 5 sec | Play the range to find the start of the action |
| A longer event | Video vector · 30 sec | Check the surrounding context |
| A description or action in the existing annotations | Semantic annotations | Compare the underlying description |
| Exact words from an annotation | Local annotations (no key) | Look for the literal highlight |

Each mode needs the corresponding index. In the film example, searching for `霓虹` (“neon”) yielded [this result](screenshots/v1.3.0/tour/find-en.webp). Play it to check the actual footage.

![Playback of the neon search result](screenshots/v1.3.0/tour/preview.webp)

## Make a rough cut

**Starting from footage:** In **Auto Director**, select indexed footage and choose the default story rules or upload your own. Generate an outline. Expand each node to check the referenced file and time range. Adjust the beats and their durations, confirm the outline, then choose a voice source.

**Starting from a script:** In **Scripts & Voiceover**, paste text or import a `.txt`, `.md` or `.srt` file. Save it and upload a recording or configure text-to-speech. Check the active voiceover and duration before generating the cut. Recheck the audio after script changes.

![Script entry with options for generated speech and a recorded voiceover](screenshots/v1.3.0/tour/voice.webp)

**Working on a series:** Open the Markdown and recorded voiceover batch tool. For the example below, select `001_Bridge.wav` and `002_Neon.wav` along with the Markdown file.

```markdown
## 001 Bridge
Two people stop on a bridge.

## 002 Neon
Night falls. The neon lights come on.
```

Each batch holds up to 100 entries. Pairing uses filenames, not speech recognition. It does not call AI. Review duplicates and listen to the recordings before confirming the import. Generating cuts uses your configured AI service and runs sequentially. Keep the page open. Output options include 16:9, 9:16 and 1:1. [More formats and resume behavior (Chinese)](batch-narration.md)

## Review and hand off

1. Open **Rough Cut** and filter to shots needing review. Missing footage, fallback, reuse and weak-match warnings are prompts for a human check, not automatic errors.
2. Rematch a shot or select an alternative manually. Rematching checks existing S/A/B candidates for sufficient duration and non-overlapping source ranges. It keeps the shot if it crosses a narration boundary or nothing fits.
3. Confirm, lock and save. Locks belong to this draft only. Batch replacements can be undone together.
4. Save and export a portable Jianying draft, or choose OTIO in the export tools. Check the first and last shots, subtitles, duration and media references. These are editable projects, not rendered movies. Verify the handoff in the recipient’s editor.

![Reopened cut with shot two locked at 00:03](screenshots/v1.3.0/tour/saved.webp)

<a name="lan"></a>

## Share a library over LAN

![Studio builds the index, a background host shares it and clients find local media](screenshots/v1.3.0/tour/network-en.webp)

Studio and the host normally run on the same machine. **Use a trusted private network only.** This is read-only search and preview, not collaborative editing or enterprise access control. Do not expose the ports to the internet. The Chinese labels below match the Windows companion tools.

### Host PC: the machine with the index

1. Verify a known search in Studio. Run `ClipAtlasSearchSetup.exe` and check **这台电脑存有标注库（安装后打开共享端）** to open the host after installation.
2. In **ClipAtlas 素材库共享端**, verify the data directory. Select the parent of `projects` and `library`, usually `data`, **not** the folder containing the original footage.
3. The host tries to start automatically. After changing the folder or if startup fails, select **设置常开共享 / 修复**. Once the host reports **常开共享已启用**, note its computer name or LAN IP.
4. You can close the settings window and Studio. The host starts at Windows sign-in. Keep that PC awake and connected.

### Editor’s PC: search and preview

1. Run `ClipAtlasSearchSetup.exe` without selecting the host option. Open **ClipAtlas 素材搜索**.
2. Click **发现电脑** to discover the host, or enter its computer name or LAN IP. Click **连接素材库** and select one or more projects.
3. Try **本地标注（免 Key）** with a known annotation and play the result. Reusing the index does not make all searches free: vector queries may call the host’s configured service.
4. Have copies of the originals? Under **我的本地素材**, choose **选择本地素材文件夹**, then **扫描 / 刷新**. Once matched, use **播放本地命中片段** to play the local range or **一键定位本地文件** to reveal the file.

![Search client matching the bridge shot to a local copy; host, address and local paths masked](screenshots/v1.3.0/tour/lan.webp)

| Problem | First check |
| --- | --- |
| Host not listed | Enter its LAN IP directly. Discovery uses UDP 29641. |
| Direct connection fails | Confirm the host is running. With administrator approval, use **允许局域网访问（防火墙）** on the host and check local-subnet rules for TCP 29640 and UDP 29641. |
| Connected but no projects | Check the shared data directory and select a project in the client. |
| Local file not playing | Rescan after changes. Verification compares size and sampled content. Select a copy if several match. If the host cannot read the original, check same-name suggestions manually. |

<a name="settings"></a>

## Services, storage and migration

**Cloud services.** In **Settings**, enter a Bailian / DashScope key and its regional endpoint. Check the models, save and restart. Configure text-to-speech separately. Validation and inference may incur charges. Make sure you have permission to send the necessary frames, media excerpts or text to the provider.

![Unconfigured Bailian panel with checks for video embeddings, visual understanding, OCR and ASR](screenshots/v1.3.0/tour/config-en.webp)

**Move the cache.** Wait for indexing to finish. Select a destination in Settings and choose **Move to this folder**. The app backs up the database, copies and verifies the cache, then updates references and removes the old cache. Originals stay in place. Migration and reset each retain three recent managed database backups. These do not replace a full backup.

**Windows key storage (1.3+).** On startup, the main app migrates API keys in its own `data/config/settings.json` to current-user Windows DPAPI. It verifies decryption before replacing the file. Have your keys available before moving to a different PC or account, or downgrading: older builds cannot read this format. Environment variables, previous backups and other installations are unchanged. On non-Windows source builds, use environment variables; DPAPI protection does not apply.

<a name="source"></a>

## Run from source

Use Python 3.12+, Node.js 22 and npm. Put `ffmpeg` and `ffprobe` on your PATH. In Windows PowerShell:

```powershell
git clone https://github.com/xinsen854/ClipAtlas.git
cd ClipAtlas
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,video-embedding]"
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\clipatlas.exe
```

If the browser does not open, visit [127.0.0.1:8000](http://127.0.0.1:8000). Built with FastAPI, SQLite, React, TypeScript, FFmpeg and OpenTimelineIO.

<details>
<summary>Run the test suites</summary>

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests modules/finecut/tests
npm --prefix frontend run test:run
```

</details>
