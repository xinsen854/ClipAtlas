# Third-Party Notices

ClipAtlas includes or interfaces with third-party software. Their original
copyright and license terms remain applicable.

## SentrySearch compatibility code

The vendored compatibility code under `clipatlas/vendor/sentrysearch/` is
licensed under Apache License 2.0. See
[`clipatlas/vendor/sentrysearch/LICENSE`](clipatlas/vendor/sentrysearch/LICENSE).

## Python and JavaScript dependencies

Dependencies declared in `pyproject.toml`, `frontend/package.json`, and their
lock files remain under the licenses selected by their respective authors.
Consult the package metadata and upstream repositories before redistributing
bundled binaries.

## FFmpeg in Windows releases

The v1.2.0 Windows bundle includes FFmpeg/ffprobe 8.1.1 from
[Gyan's FFmpeg builds](https://www.gyan.dev/ffmpeg/builds/), built with
`--enable-gpl --enable-version3`. These executables retain their GPLv3-or-later
terms; ClipAtlas's separate commercial license does not replace them.
The distributor's build information, source links and license are available
on that page; upstream source is at [FFmpeg n8.1.1](https://github.com/FFmpeg/FFmpeg/tree/n8.1.1).
The bundled license text is in `licenses/ffmpeg/LICENSE`.

## Documentation media

The v1.2.0 runtime screenshots contain excerpts from *Sintel* (2010) and
*Tears of Steel* (2012), Blender Foundation, licensed under
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
Sources: [Sintel](https://durian.blender.org/) and
[Tears of Steel](https://mango.blender.org/).
The three geometric sample videos shipped with ClipAtlas are original demo
assets; their supplied annotations are human-authored, not model outputs.

The [v1.3.0 product tour](docs/screenshots/v1.3.0/tour) includes excerpts from
[*Tears of Steel*](https://mango.blender.org/) (2012), © Blender Foundation,
licensed under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
The screenshots, shot-replacement GIF and draft read-back diagrams use selected
clips and frames, cropped or resized for the documentation. Captions, overlays
and the timeline layout were added for the demonstration. The sample project,
annotations and edit decisions are illustrative and are not part of the film.
