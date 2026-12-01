---
name: compress
description: "Shrink video, GIF, PDF, or EPUB files with the local `shrink` workflow when size reduction or a file-size cap is requested."
metadata:
  version: 1.1.0
---

# Compress

Orchestrates compression for videos, GIFs, PDFs, and EPUBs using the bundled Python scripts as the engine. The skill is a thin routing + defaults layer; the scripts do the actual work.

## Scripts (the core)

The scripts ship inside this skill folder:

```
<skill-dir>/
├── scripts/
│   ├── compress_video.py   # video and GIF → MP4 (libx264)
│   ├── compress_pdfs.py    # PDF
│   └── compress_epub.py    # EPUB
└── bin/shrink              # optional CLI wrapper
```

`<skill-dir>` is the folder that holds this SKILL.md (for example `~/.claude/skills/compress`). Use its absolute path in every command below.

Requirements: `ffmpeg` for video and GIF, Ghostscript (`gs`) for PDF. Optional: poppler's `pdfimages` (PDF image-loss check) and the Python package Pillow (EPUB image compression). If a tool is missing, tell the user which one and how to install it (`brew install ffmpeg ghostscript poppler`, `pip install Pillow`).

## CLI shortcut (optional)

`bin/shrink` is a shell wrapper that applies the same routing and color-safe GIF defaults as this skill. It finds the scripts relative to its own location, so it works when symlinked onto PATH (for example `ln -s <skill-dir>/bin/shrink ~/.local/bin/shrink`).

**The command is `shrink`, not `compress`** — macOS ships `/usr/bin/compress` (BSD utility), a different tool.

```bash
shrink <file>          # auto-routes by extension
shrink *.gif           # batch
shrink file.gif -c 18  # override default CRF
shrink book.pdf -t 15  # PDF with a 15 MB cap
```

For Claude's purposes, prefer calling the Python scripts directly (more transparent in the transcript). The CLI exists for cross-tool use (Codex, Cursor, terminal) and as a fallback.

## Routing

| Input extension | Tool | Default invocation |
|---|---|---|
| `.mp4`, `.mov`, `.mkv`, `.webm`, `.avi` | `compress_video.py` | `python3 <skill-dir>/scripts/compress_video.py "<input>" -t <target_MB> -p slow` |
| `.gif` | `compress_video.py` (with color flags) | `python3 <skill-dir>/scripts/compress_video.py "<input>" -c 23 -p slow --pix-fmt yuv444p --color-range pc --colorspace bt709` |
| `.pdf` | `compress_pdfs.py` | `python3 <skill-dir>/scripts/compress_pdfs.py "<input>" -t <target_MB>` |
| `.epub` | `compress_epub.py` | `python3 <skill-dir>/scripts/compress_epub.py "<input>"` |

## Workflow

1. **Identify** input file(s) and the size cap if user mentioned one ("under 15 MB", "fit in email"). If no cap given, default to CRF 23 (videos) or script defaults (PDF/EPUB). For PDFs the script default is a 50 MB cap, so always pass `-t` when the user wants a smaller file.
2. **Verify** file exists and check current size (`ls -lh "<path>"`).
3. **Route** by extension using the table above.
4. **Run** in parallel for multi-file batches (one Bash call per file in the same message).
5. **Report** a results table: original size, new size, % reduction, output path.
6. **Surface** the playback caveat for `yuv444p` outputs only if the user mentions a target platform that requires `yuv420p`.

## GIF → MP4 color-safe recipe

`compress_video.py` defaults to ffmpeg's standard `yuv420p` with no range/colorspace tagging, which causes visible color shift on GIFs (washed/dim colors, chroma blur). The script now accepts three optional flags that fix this:

```bash
python3 <skill-dir>/scripts/compress_video.py "<input>.gif" \
  -c 23 -p slow \
  --pix-fmt yuv444p \
  --color-range pc \
  --colorspace bt709
```

The `--colorspace` flag sets `-colorspace`, `-color_primaries`, and `-color_trc` together (they're a triplet that almost always travels in lockstep for typical content).

**Note**: ffmpeg auto-promotes `yuv444p` + `color_range pc` to `yuvj444p` (the legacy "full-range YUV" pixel format). This is correct and renders identically on modern players.

### CRF guidance

| CRF | Quality | Typical size for short banner GIF (~140 MB source) |
|---|---|---|
| 18 | Visually lossless | 25-30 MB |
| 20 | Indistinguishable from source | 8-12 MB |
| 23 | Visually transparent (recommended default) | 2-5 MB |
| 26 | Slight softening on flat areas | 1-2 MB |
| 28 | Visible artifacts on animated content | <1 MB |

### Hard size targets (when CRF guess might miss)

For a guaranteed under-X-MB output, replace `-c <crf>` with `-t <target_MB>`. The script's bitrate mode uses:

```
target_video_bitrate_kbps = (target_MB * 8192 / duration_sec) * 0.9
```

The 0.9 leaves 10% margin for container overhead. The color flags (`--pix-fmt`, `--color-range`, `--colorspace`) work the same way in bitrate mode.

## Compatibility notes

- `yuv444p` plays correctly in: VLC, Chrome, Firefox, modern QuickTime, Telegram, Discord.
- `yuv444p` is rejected by: some older players, certain social platforms (Twitter/X is fine, some Instagram contexts can be picky), legacy Windows Media Player.
- **Fallback for max compatibility** (still preserves color range, sacrifices a bit of chroma resolution):
  ```bash
  python3 <skill-dir>/scripts/compress_video.py "<input>.gif" \
    -c 23 -p slow \
    --pix-fmt yuv420p \
    --color-range pc \
    --colorspace bt709
  ```
  This produces a file that plays in virtually every player at the cost of slightly fuzzier color edges (chroma is downsampled 2:1 in both dimensions).

## PDF behavior

`compress_pdfs.py` works toward a size cap, not a quality setting:

- The cap is 50 MB unless `-t <target_MB>` is given. A PDF already under the cap is skipped untouched.
- It tries Ghostscript levels from best to smallest (`prepress` 300 dpi → `printer` 200 → `ebook` 150 → `screen` 96) and stops at the first one under the cap.
- A level that loses images is rejected (counted with `pdfimages`; the check is skipped if poppler is not installed).
- The compressed PDF **replaces the input**. The untouched input is kept beside it as `<original_stem>_original.pdf`. Tell the user both paths.
- With no file arguments it processes every PDF in the current directory. Always pass the file path.
- If no level gets under the cap, the input is left as it was and the script exits with status 1.

## When the user wants GIF output (not MP4)

The Python script outputs MP4 only. If the user explicitly needs GIF format (some old email clients, certain Notion/Slack contexts):

```bash
# Two-pass palette-based GIF for best quality at small size
ffmpeg -i "<input>" -vf "fps=15,scale=720:-1:flags=lanczos,palettegen=stats_mode=diff" -y palette.png
ffmpeg -i "<input>" -i palette.png -lavfi "fps=15,scale=720:-1:flags=lanczos,paletteuse=dither=bayer:bayer_scale=5" -y "<output>.gif"
rm palette.png
```

Adjust `fps` (10-15) and `scale` width (480-1080) to hit a size target — staying as GIF requires aggressive frame-rate/dimension reduction to fit under tight caps.

## Output naming convention

- Video, GIF, EPUB: `<original_stem>_compressed.<ext>` in the same directory as the source (`.mp4` for video and GIF). Use `-o <path>` on `compress_video.py`, or a second positional argument on `compress_epub.py`, when the user wants another location.
- PDF: the input path holds the compressed file; the original is kept as `<original_stem>_original.pdf`.

## Reporting format

After compression, return a markdown table:

```markdown
| File | Original | Compressed | Reduction |
|---|---|---|---|
| name.gif | 145 MB | 2.2 MB | 98.5% |
```

Then a one-line summary of where the files were saved. Surface compatibility caveats only if relevant to the user's stated use case.
