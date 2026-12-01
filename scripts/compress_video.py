#!/usr/bin/env python3
"""
Video Compression Script
Compresses MP4 videos (especially those >600MB) to smaller file sizes.
Requires ffmpeg to be installed on your system.
"""

import subprocess
import os
import sys
from pathlib import Path


def get_video_info(input_path):
    """Get video duration and size info."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size",
        "-of", "default=noprint_wrappers=1",
        input_path
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        info = {}
        for line in result.stdout.strip().split('\n'):
            key, value = line.split('=')
            info[key] = float(value)
        return info
    except Exception:
        return None


def compress_video(input_path, output_path=None, target_size_mb=None, crf=28, preset="medium",
                   pix_fmt=None, color_range=None, colorspace=None):
    """
    Compress a video file.

    Args:
        input_path: Path to input video file
        output_path: Path for output file (default: input_compressed.mp4)
        target_size_mb: Target file size in MB (optional, uses bitrate calculation)
        crf: Constant Rate Factor (18-28 recommended, higher = smaller file)
        preset: Encoding speed preset (ultrafast, fast, medium, slow, veryslow)
        pix_fmt: Pixel format (e.g. yuv420p, yuv444p). Omit for ffmpeg default.
        color_range: Color range tag ('pc' for full 0-255, 'tv' for limited 16-235).
        colorspace: Color matrix/primaries/transfer (e.g. bt709, bt601, bt2020).
                    Sets -colorspace, -color_primaries, and -color_trc together.
    """
    input_path = Path(input_path)
    
    if not input_path.exists():
        print(f"Error: Input file '{input_path}' not found.")
        return False
    
    if output_path is None:
        output_path = input_path.parent / f"{input_path.stem}_compressed.mp4"
    else:
        output_path = Path(output_path)
    
    original_size = input_path.stat().st_size / (1024 * 1024)
    print(f"Original file size: {original_size:.2f} MB")

    # Optional color/format ffmpeg flags (empty list when none requested → no behavior change)
    extra_args = []
    if pix_fmt:
        extra_args += ["-pix_fmt", pix_fmt]
    if color_range:
        extra_args += ["-color_range", color_range]
    if colorspace:
        extra_args += [
            "-colorspace", colorspace,
            "-color_primaries", colorspace,
            "-color_trc", colorspace,
        ]

    if target_size_mb:
        # Calculate bitrate for target size
        info = get_video_info(str(input_path))
        if info and 'duration' in info:
            duration = info['duration']
            # Target bitrate in kbps (with some margin for audio)
            target_bitrate = int((target_size_mb * 8192) / duration * 0.9)
            audio_bitrate = 128
            video_bitrate = max(target_bitrate - audio_bitrate, 500)
            
            print(f"Video duration: {duration:.2f} seconds")
            print(f"Target video bitrate: {video_bitrate} kbps")
            
            cmd = [
                "ffmpeg", "-i", str(input_path),
                "-c:v", "libx264",
                "-b:v", f"{video_bitrate}k",
                "-maxrate", f"{int(video_bitrate * 1.5)}k",
                "-bufsize", f"{video_bitrate * 2}k",
                "-preset", preset,
                "-c:a", "aac",
                "-b:a", f"{audio_bitrate}k",
                "-movflags", "+faststart",
                *extra_args,
                "-y",
                str(output_path)
            ]
        else:
            print("Could not determine video duration, using CRF mode instead.")
            target_size_mb = None
    
    if not target_size_mb:
        # Use CRF mode for quality-based compression
        cmd = [
            "ffmpeg", "-i", str(input_path),
            "-c:v", "libx264",
            "-crf", str(crf),
            "-preset", preset,
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            *extra_args,
            "-y",
            str(output_path)
        ]
    
    print(f"\nCompressing video...")
    print(f"Output: {output_path}")
    print("-" * 50)
    
    try:
        subprocess.run(cmd, check=True)
        
        new_size = output_path.stat().st_size / (1024 * 1024)
        reduction = ((original_size - new_size) / original_size) * 100
        
        print("-" * 50)
        print(f"Compression complete!")
        print(f"New file size: {new_size:.2f} MB")
        print(f"Size reduction: {reduction:.1f}%")
        print(f"Output saved to: {output_path}")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"Error during compression: {e}")
        return False
    except FileNotFoundError:
        print("Error: ffmpeg not found. Please install ffmpeg first.")
        print("  Ubuntu/Debian: sudo apt install ffmpeg")
        print("  macOS: brew install ffmpeg")
        print("  Windows: Download from https://ffmpeg.org/download.html")
        return False


def main():
    if len(sys.argv) < 2:
        print("Usage: python compress_video.py <input_video> [options]")
        print("\nOptions:")
        print("  --output, -o        Output file path")
        print("  --target-mb, -t     Target file size in MB")
        print("  --crf, -c           Quality (18-28, default: 28, lower = better quality)")
        print("  --preset, -p        Speed preset (ultrafast/fast/medium/slow/veryslow)")
        print("  --pix-fmt           Pixel format (e.g. yuv420p, yuv444p)")
        print("  --color-range       Color range ('pc' = full 0-255, 'tv' = limited 16-235)")
        print("  --colorspace        Color matrix/primaries/transfer (e.g. bt709, bt601)")
        print("\nExamples:")
        print("  python compress_video.py video.mp4")
        print("  python compress_video.py video.mp4 -t 100")
        print("  python compress_video.py video.mp4 -c 23 -p slow")
        print("  python compress_video.py video.mp4 -o output.mp4 -t 200")
        print("  python compress_video.py anim.gif -c 23 --pix-fmt yuv444p --color-range pc --colorspace bt709")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = None
    target_size_mb = None
    crf = 28
    preset = "medium"
    pix_fmt = None
    color_range = None
    colorspace = None

    i = 2
    while i < len(sys.argv):
        arg = sys.argv[i]
        if arg in ("--output", "-o") and i + 1 < len(sys.argv):
            output_path = sys.argv[i + 1]
            i += 2
        elif arg in ("--target-mb", "-t") and i + 1 < len(sys.argv):
            target_size_mb = float(sys.argv[i + 1])
            i += 2
        elif arg in ("--crf", "-c") and i + 1 < len(sys.argv):
            crf = int(sys.argv[i + 1])
            i += 2
        elif arg in ("--preset", "-p") and i + 1 < len(sys.argv):
            preset = sys.argv[i + 1]
            i += 2
        elif arg == "--pix-fmt" and i + 1 < len(sys.argv):
            pix_fmt = sys.argv[i + 1]
            i += 2
        elif arg == "--color-range" and i + 1 < len(sys.argv):
            color_range = sys.argv[i + 1]
            i += 2
        elif arg == "--colorspace" and i + 1 < len(sys.argv):
            colorspace = sys.argv[i + 1]
            i += 2
        else:
            i += 1

    ok = compress_video(input_path, output_path, target_size_mb, crf, preset,
                        pix_fmt, color_range, colorspace)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
