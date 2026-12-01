# compress

A [Claude Code](https://claude.com/claude-code) skill that makes video, GIF, PDF, and EPUB files smaller. It also gives you a `shrink` command for the terminal.

## What it does

You give Claude a file and, if you want, a size limit. Claude picks the right script for the file type, runs it, and shows you the size before and after.

| File type | What happens | Tool it uses |
|-----------|--------------|--------------|
| `.mp4` `.mov` `.mkv` `.webm` `.avi` | Re-encoded to a smaller MP4, by quality or to a size limit. | ffmpeg |
| `.gif` | Converted to MP4 with settings that keep the colors correct. | ffmpeg |
| `.pdf` | Images are downsampled until the file is under the size limit. | Ghostscript |
| `.epub` | Images are recompressed and the book is repacked. | Python, Pillow |

## When to use it

- A video is too big to send or upload.
- A GIF is tens of megabytes and an MP4 would do the same job.
- A PDF is over an upload or email limit.
- An ebook is heavy because of its images.

## What you need

- macOS or Linux, with Python 3.
- [ffmpeg](https://ffmpeg.org) for video and GIF.
- [Ghostscript](https://www.ghostscript.com) for PDF.
- Optional: poppler (`pdfimages`), so the PDF script can check that no images were lost.
- Optional: Pillow, so the EPUB script can compress images. Without it, the book is only repacked.

On macOS with Homebrew:

```bash
brew install ffmpeg ghostscript poppler
pip install Pillow
```

## Install

1. Clone this repo into your Claude Code skills folder. The folder name must be `compress`:

   ```bash
   git clone https://github.com/saiafgamal/compress-skill.git ~/.claude/skills/compress
   ```

2. Optional: put the `shrink` command on your PATH. The folder `~/.local/bin` must be in your PATH.

   ```bash
   mkdir -p ~/.local/bin
   ln -s ~/.claude/skills/compress/bin/shrink ~/.local/bin/shrink
   ```

3. Start a new Claude Code session. The skill is ready.

## How to use it

### With Claude

Ask in plain words, or type `/compress`:

- "Compress this video to under 25 MB: ~/Movies/demo.mov"
- "Shrink all the GIFs in this folder."
- "This PDF must be under 10 MB for the upload form."

### In the terminal

```bash
shrink video.mp4 -t 100          # video, 100 MB limit
shrink video.mp4 -c 23 -p slow   # video, by quality (lower -c is better quality)
shrink anim.gif                  # GIF to MP4, colors kept
shrink anim.gif -c 18            # GIF to MP4, higher quality
shrink book.pdf                  # PDF, 50 MB limit
shrink book.pdf -t 15            # PDF, 15 MB limit
shrink book.epub
shrink *.gif                     # many files at once
```

Put the file names first and the options after them. The command is `shrink` and not `compress`, because macOS already has a different tool named `compress`.

## Where the output goes

- **Video, GIF, EPUB:** a new file next to the original, named `<name>_compressed.mp4` or `<name>_compressed.epub`. The original is not changed.
- **PDF:** the compressed PDF takes the place of the original. The original is kept next to it as `<name>_original.pdf`.

## Good to know

- **PDF size limit.** The PDF script works to a size limit. The default is 50 MB. A PDF that is already under the limit is skipped. Use `-t` to set a smaller limit.
- **PDF quality.** The script tries the best quality first (300 dpi) and goes lower (200, 150, 96 dpi) only if the file is still too big. If a level loses images, that level is rejected.
- **PDF with no file name.** `python3 scripts/compress_pdfs.py` with no file name processes every PDF in the current folder.
- **GIF colors.** GIFs are encoded as `yuv444p`, full range, BT.709. This keeps the colors right. A few old players and some social platforms do not play `yuv444p`. For those, add `--pix-fmt yuv420p`.
- **GIF stays GIF.** The scripts write MP4 only. `SKILL.md` has an ffmpeg recipe for when you need a real GIF.

## Files in this repo

| File | What it does |
|------|--------------|
| `SKILL.md` | The instructions Claude follows. |
| `scripts/compress_video.py` | Compresses video and GIF to MP4 with ffmpeg. |
| `scripts/compress_pdfs.py` | Compresses PDFs to a size limit with Ghostscript. |
| `scripts/compress_epub.py` | Compresses the images in an EPUB and repacks it. |
| `bin/shrink` | Terminal command that sends each file to the right script. |
| `agents/openai.yaml` | Name and short description for Codex. |

## License

MIT
