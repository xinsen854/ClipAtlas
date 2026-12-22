<h1 align="center"><img src="frontend/src/assets/clipatlas.svg" width="40" alt=""> ClipAtlas Studio</h1>

<p align="center"><strong>Find the right few seconds in hours of footage. Cut them into a timeline you can still edit.</strong></p>

<p align="center">
  <a href="https://github.com/xinsen854/ClipAtlas/releases/latest"><b>Download v1.3.1 for Windows</b></a> ·
  <a href="docs/guide.en.md">User guide</a> ·
  <a href="docs/guide.en.md#lan">LAN setup</a> ·
  <a href="docs/verification/v1.3.0-studio.md">Test results</a> ·
  <a href="README.md">简体中文</a>
</p>

![ClipAtlas Studio 1.3 dashboard with three clips, a voiceover and a rough cut](docs/screenshots/v1.3.0/tour/home-en.webp)

**ClipAtlas is a local-first AI video workspace for editors and production teams.** Start with a scene you remember, a script or a voiceover. Find the source footage, assemble a rough cut and hand off an editable project.

[Try it without an API key](docs/guide.en.md#demo) · [Watch a shot replacement](#review) · [Share a library over LAN](#lan)

## 01　Index footage by shot

Add a folder and browse the people, actions, locations, dialogue and on-screen text in each shot. **14 layers of analysis** cover everything from cut points to sequences. Correct a label by hand and reuse the index across projects.

<details>
<summary>See which layers ran in this example</summary>

![Indexing status for 14 layers, with OCR, transcription and multimodal indexing disabled in this example](docs/screenshots/v1.3.0/tour/layers.webp)

This view shows a pre-populated test project. Layers depend on the footage and enabled services. Several can share one analysis pass; the count does not imply 14 model calls per file.

</details>

## 02　Remember the neon lights, but not the filename?

Searching local annotations for `霓虹` (“neon”) found **00:00–00:06** in `02-Neon.mp4`. The highlight explains the match. Play the exact range to check it. For other searches, switch to **hybrid search, 5-second or 30-second video vectors, or semantic annotations**.

![Search result showing the neon shot, matching text, thumbnail and source range](docs/screenshots/v1.3.0/tour/find-en.webp)

## 03　Build a story around footage you actually have

Give **Auto Director** your own story rules or start with the defaults. Expand an outline node to see the source file and time range behind it. For this opening, check that both characters are in the bridge shot before committing to the narration.

![Manually prepared opening node referencing the first six seconds of 01-Bridge.mp4 for a three-second beat](docs/screenshots/v1.3.0/tour/story.webp)

## 04　Cut to a voiceover

Paste a script and upload a recording or generate speech. ClipAtlas matches shots to the timing of the narration. For a series, pair **up to 100 scripts** in one Markdown file with numbered recordings, review the pairs and queue the cuts. Choose landscape, portrait or square.

![Three Markdown entries paired with three WAV files by number before import](docs/screenshots/v1.3.0/tour/batch.webp)

<a name="review"></a>

## 05　Replace shot two. Keep the other three.

The subtitle says “Night falls, neon lights up,” but the picture is still on the bridge. At **00:03**, rematch the shot, lock it and save. Reopen the cut: the neon shot stays in place and the timeline still runs exactly 12 seconds.

![Three captures at the same playhead position: bridge, replacement neon shot, then the locked shot after reopening](docs/screenshots/v1.3.0/tour/review.gif)

Rematching uses existing candidates without another model call. If nothing fits, the original stays in place. [Inspect the saved timeline](docs/screenshots/v1.3.0/tour/saved.webp)

## 06　Hand off an editable project

Export a **portable Jianying draft** or an **OpenTimelineIO (OTIO) timeline**. Reading this Jianying draft back gave us **four video clips, four subtitles and one audio segment**. Each subtitle lines up with its three-second shot.

![Timeline reconstructed from the exported file: bridge, neon, machine, bridge](docs/screenshots/v1.3.0/tour/timeline-en.webp)

*This diagram comes from the draft file, not the Jianying desktop UI. [See export checks for a 613.980-second recording and a one-hour synthetic video.](docs/verification/v1.3.0-studio.md)*

<a name="lan"></a>

## 07　Index once. Let the team search over LAN.

Studio builds the index. A background host shares it for read-only search and preview across projects. Editors don't need a copy of the database. If they have their own media, the client checks file size and content samples to find local copies.

![Studio indexes the footage, the library host shares annotations and the search client locates local copies](docs/screenshots/v1.3.0/tour/network-en.webp)

**In our test**, a search for `桥上` (“on the bridge”) matched a copy in a separate folder and played it locally. [See the client result](docs/screenshots/v1.3.0/tour/lan.webp) · [Set up the host and client](docs/guide.en.md#lan)

![Search client playing a local copy of the bridge conversation](docs/screenshots/v1.3.0/tour/localPlay.webp)

## 08　Keep projects local. Choose when to use cloud services.

Projects, indexes and drafts stay on your machine by default. Move the cache to another drive with a database backup first. On Windows, **DPAPI** protects saved API keys under your account. Cloud analysis, story planning and speech synthesis may send media excerpts or text to a provider and incur charges.

[Model settings and migration](docs/guide.en.md#settings) · [Run from source](docs/guide.en.md#source) · [Changelog](CHANGELOG.md)

---

Footage: [*Tears of Steel*](THIRD_PARTY_NOTICES.md) © Blender Foundation, CC BY 3.0. The running app used hand-written annotations, story nodes and shot candidates. The LAN check ran over loopback on one PC. [Test scope and limitations](docs/verification/v1.3.0-studio.md)

[Contribute](CONTRIBUTING.md) · [Report an issue](https://github.com/xinsen854/ClipAtlas/issues) · [AGPL-3.0-or-later](LICENSE) · [Commercial licensing](COMMERCIAL_LICENSE.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)
