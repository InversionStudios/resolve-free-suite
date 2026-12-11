# Resolve Free Suite

An all-in-one external automation suite for the **free** version of DaVinci
Resolve (19.1+), where `UIManager` and the external scripting API are locked to
Studio. Everything is generated outside Resolve as standard interchange files
(OTIO, FCPXML, EDL, SRT) and imported through **File > Import > Timeline** or
**File > Import > Timeline Markers from EDL**.

Built with PyQt6, uv, and the
[davinci-auto-marker](https://github.com/inversionstudios/davinci-auto-marker)
engine.

## Modules

| Sidebar tab | What it does |
| --- | --- |
| Beat Sync & Montage | Beat/drop/section detection, markers, and a b-roll montage cut to the beat grid |
| Silence Cutter | auto-editor silence removal exported as FCPXML |
| AI Captions | Local faster-whisper subtitles, 1-3 word shorts, OTIO keyword markers |
| Vertical Reframe | 9:16 face/motion tracking with FCPXML pan keyframes or a cropped video |
| Batch & Proxies | Multi-track OTIO assembly and ProRes Proxy / H.264 VideoToolbox proxies |
| Import & Modify | Round-trip existing Resolve timelines: trim, shift, relink media, attach audio, SRT markers, re-export |
| Loudness | Two-pass ffmpeg loudnorm to -14 / -16 / -23 LUFS |
| CSV Timeline | Spreadsheet-to-OTIO rough cut with markers |
| Resolve Scripts | Headless `app:GetResolve()` Python/Lua scripts installed into Resolve's Scripts menu |

All timeline exports use absolute `file:///Users/...` URIs and SMPTE frame
math (including drop-frame timecode at 29.97 and 59.94) from the
davinci-auto-marker engine.

## Requirements

- macOS on Apple Silicon (Intel works too)
- [uv](https://docs.astral.sh/uv/)
- For development only: ffmpeg and ffprobe on `PATH` (`brew install ffmpeg`).
  The packaged `.app` bundles ffmpeg, ffprobe, auto-editor, and the base
  Whisper model, so end users install nothing.

## Setup

```bash
uv sync
```

Dependencies are managed exclusively with `uv add` (never pip):

```bash
uv add PyQt6 auto-editor faster-whisper opencv-python pyinstaller
uv add "git+https://github.com/inversionstudios/davinci-auto-marker"
```

Optional drum-stem isolation for Beat Sync:

```bash
uv add demucs
```

## Run

```bash
uv run main.py
```

Headless smoke test (useful in CI):

```bash
QT_QPA_PLATFORM=offscreen uv run main.py --smoke-test
```

## Modifying an existing Resolve timeline (with audio)

1. In Resolve, open the timeline and export it with **File > Export >
   Timeline...** (or right-click the timeline in the Media Pool >
   **Timelines > Export**).
2. Choose a format:
   - **OTIO (.otio)** - best round-trip: tracks, clips, gaps, and markers.
   - **FCPXML (.fcpxml)** - keeps video/audio tracks and clip audio; best when
     the audio layout matters.
   - **FCP 7 XML (.xml)** - works with older Resolve versions and most NLEs.
   - **EDL (.edl)** - a flat cut list: one track, no track names or effects.
3. Audio: FCPXML and OTIO preserve separate audio tracks. EDL flattens them,
   so export FCPXML/OTIO if you need dialogue, music, or stems intact, and
   make sure every audio track is enabled before exporting.
4. Open the **Import & Modify** tab, load the file, press **Inspect**, then
   choose your changes: shift content, set a new start timecode, trim in/out,
   relink media roots, attach an audio file to a track, add markers from an
   SRT, drop audio or empty tracks, close gaps, or rename tracks.
5. Export as OTIO/FCPXML/XML/EDL and bring it back with **File > Import >
   Timeline** in Resolve.

Media stays linked by absolute `file://` URLs. If the timeline came from
another machine, use the relink fields to point the old media root at the new
one.

## Importing into Resolve Free

- **Timeline:** File > Import > Timeline, then pick the `.otio`, `.fcpxml`, or
  `.edl` file.
- **Markers:** File > Import > Timeline Markers from EDL (the Beat Sync EDL is
  written as a CMX 3600 marker list with Resolve colour names).
- **Subtitles:** drag the `.srt` onto the timeline or use the Subtitle track.
- **Scripts:** the Resolve Scripts page copies generated scripts to
  `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility`
  (user) or the system-wide `/Library/...` folder (admin). They show up under
  **Workspace > Scripts > Utility**.

## Building the macOS app

```bash
./build_app.sh
open "dist/Resolve Free Suite.app"
```

The script runs `uv sync`, stages ffmpeg/ffprobe with their non-system dylibs,
fetches the faster-whisper base model, bundles the `auto-editor` binary, and
uses `uv run pyinstaller` to produce a double-clickable app inside `dist/`.
The resulting app has no external runtime dependencies.

## Design

The UI follows the dark Linear-inspired system documented in
[DESIGN.md](DESIGN.md): near-black canvas, a four-step surface ladder,
hairline borders, one lavender accent, and SF Pro typography.

## Project layout

```
main.py
build_app.sh
src/resolve_suite/
  core/       processing engines (ffmpeg, beat sync, captions, reframe, ...)
  ui/         PyQt6 window, theme, widgets, and sidebar pages
  workers/    QThread jobs with cancel support and streamed logs
```

## Notes

- Heavy work runs on QThreads; the Cancel button aborts subprocesses and
  long-running analysis loops without freezing the UI.
- faster-whisper uses the experimental Apple Metal (MPS) backend when
  available and falls back to CPU int8.
- The base Whisper model ships inside the app and works offline. Larger model
  sizes download from Hugging Face on first use.
- Demucs stem isolation is optional. Without it, Beat Sync still works on the
  full mix.
