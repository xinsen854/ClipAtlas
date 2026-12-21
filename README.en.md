<h1 align="center"><img src="frontend/src/assets/clipatlas.svg" width="38" alt=""> ClipAtlas</h1>

<p align="center"><strong>Find the moment. Cut to the voiceover. Change one shot without rebuilding the timeline.</strong></p>

<p align="center">
  <a href="README.md"><b>简体中文</b></a> · English ·
  <a href="https://github.com/xinsen854/ClipAtlas/releases/latest">Windows download</a> ·
  <a href="CHANGELOG.md">Changelog (中文)</a> ·
  <a href="docs/verification/v1.3.0-studio.md">Test report</a>
</p>

![ClipAtlas Studio 1.3 dashboard showing three source clips, a voiceover track and a 12-second rough cut](docs/screenshots/v1.3.0/workbench-en.webp)

**ClipAtlas is a local-first AI video workspace for editors and production teams.** Search the footage on your drives by what you see, what you hear, or what appears on screen. Jump to the source timecode, build a rough cut from those moments, then take an editable timeline into Jianying or an OpenTimelineIO workflow.

> **Windows downloads.** From the [latest release](https://github.com/xinsen854/ClipAtlas/releases/latest), choose `ClipAtlasSetup-v<version>.exe` for the editing workstation or `ClipAtlasSearchSetup.exe` for a read-only LAN client. You only need one.

## Fix shot 2. Keep the other three.

The script calls for a green background. The rough cut repeats the previous blue shot instead. In **Rough Cut**, filter for flagged shots, select shot 2 and choose **Rematch shot**. Both screenshots show the playhead at 00:03 in the same 12-second cut.

| Before · the cut repeats the blue shot | After · the green candidate takes its place |
| :---: | :---: |
| [![Blue fallback with a green alternative in the candidate panel](docs/screenshots/v1.3.0/review.webp)](docs/screenshots/v1.3.0/review.webp) | [![Green replacement in the same three-second slot](docs/screenshots/v1.3.0/rematch.webp)](docs/screenshots/v1.3.0/rematch.webp) |

- **Review what needs a decision.** The queue flags missing media, fallbacks, reuse, generic footage, weak matches and newly rematched shots. A flag is a prompt to look closer, not a verdict.
- **Keep the timing.** Rematching uses the plan’s existing S/A/B candidates. It avoids overlapping source ranges and makes no new model call. If no candidate fits or the shot crosses a narration boundary, the original stays in place.
- **Protect approved edits.** Choose **Approve & lock** and save. In the filtered queue, approval advances to the next flagged shot. You can rematch the remaining shots as a batch and undo the batch in one step. Locks belong to the saved draft, not to future cuts.

[See the lock after reopening the draft](docs/screenshots/v1.3.0/locked.webp) · [Check the exported shot order and duration](docs/verification/v1.3.0-studio.md)

## Start with footage or a finished script

| What you have | Where to start | What you get |
| --- | --- | --- |
| Hours of unsorted footage | **Library → Search** | Search visuals, speech, on-screen text and annotations. Inspect why a result matched and play the exact source range. |
| A shoot but no story yet | **Auto Director** | Explore story ideas grounded in indexed clips. Check the supporting footage for each beat before building a rough cut. |
| A script and a recorded or synthetic voiceover | **Scripts & Voiceover** | Break the script into visual requirements, match clips to the narration and lay out source in/out points on the timeline. |
| A rough cut ready for handoff | **Rough Cut** | Replace, trim and split shots, adjust effects and export a Jianying draft or OTIO timeline. The handoff stays editable. |

<details>
<summary><b>Inside the index: 14 dimensions and examples from real footage</b></summary>

| Layers | Indexed information | Editing question |
| --- | --- | --- |
| 01–03 | Media metadata, shot boundaries, representative frames | Where does this shot start and how much can I use? |
| 04–08 | Description, subjects, actions, setting, mood | Who is doing what, where, and how does the scene feel? |
| 09–10 | On-screen text (OCR), speech transcripts (ASR) | Did someone say it, or did it appear on screen? |
| 11–14 | Shot meaning, continuous passages, multimodal embeddings, timing | Are these shots part of one event? Is the passage long enough? |

These are capability groups, not 14 mandatory model calls per video. Coverage depends on the footage, enabled processing stages and providers. Manual corrections feed back into search. Cross-language semantic search requires an embedding model that supports the languages involved.

**Real footage in the earlier v1.2.0 UI:** [Visual evidence](docs/screenshots/v1.2.0/search-evidence.webp) · [Speech search](docs/screenshots/v1.2.0/search-speech.webp) · [Auto Director](docs/screenshots/v1.2.0/ai-director.webp) · [Script & voiceover](docs/screenshots/v1.2.0/script-voiceover.webp) · [Read-only LAN search](docs/screenshots/v1.2.0/lan-search.webp)

</details>

## Try search without an API key

1. On the [welcome screen](docs/screenshots/v1.3.0/welcome.webp), choose **Import samples and try locally**. Use **EN** in the top bar to switch the interface.
2. In **Local annotations (no key)**, paste `白色方块` (“white square”). Both the red and blue clips match. Search for `绿色` (“green”) and only one clip remains.
3. Check the highlighted text under **Why this matched**. Play the matching range to verify it against the original.

![Local annotation results for the Chinese phrase meaning white square, with a matching thumbnail and source time range](docs/screenshots/v1.3.0/search-en.webp)

The three built-in clips use hand-written Chinese annotations. The local demo matches text literally and uses no model credits. The four-shot review cut shown above is a separate test fixture, not a draft generated by importing the samples.

**Bring your own footage.** Create a project and add a local media folder. For cloud analysis, configure a Bailian / DashScope key and its regional endpoint, verify, save and restart. Teams can enable read-only LAN search and preview through the companion client without copying the entire library.

**Local-first does not mean every feature runs offline.** Projects, indexes and drafts live on your machine by default. Key validation and cloud features may incur charges. Depending on the task, analysis, story planning or speech synthesis may send frames, media excerpts or text to your provider. Quit the app and back up `data` before upgrading.

**Windows key storage (1.3+).** On startup, the main app migrates API keys in its own `data/config/settings.json` to current-user Windows DPAPI. It verifies decryption before replacing the file. Have your keys available before moving to a different PC or account, or downgrading: older builds cannot read this format. Environment variables, previous backups and other installations are unchanged. On non-Windows source builds, use environment variables; DPAPI protection does not apply.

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

[Contribute](CONTRIBUTING.md) · [Report an issue](https://github.com/xinsen854/ClipAtlas/issues) · [AGPL-3.0-or-later](LICENSE) · [Commercial licensing](COMMERCIAL_LICENSE.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)
