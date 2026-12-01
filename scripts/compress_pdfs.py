#!/usr/bin/env python3
"""
PDF Compression Script
Compresses PDFs to be under a target size (default 50 MB), trying the highest
quality level first. Uses Ghostscript.

Usage:
  python compress_pdfs.py                    all PDFs in the current folder
  python compress_pdfs.py a.pdf b.pdf        only these files
  python compress_pdfs.py a.pdf -t 15        target 15 MB instead of 50

A compressed PDF replaces the input. The input is kept as <name>_original.pdf.
"""

import subprocess
import os
import sys
from pathlib import Path
import shutil

# Default target size in bytes (50 MB)
TARGET_SIZE = 50 * 1024 * 1024

# Compression quality levels (from highest quality to most compressed)
# - prepress: 300 dpi, highest quality for printing
# - printer: 200 dpi, good quality for printing
# - ebook: 150 dpi, good quality for on-screen viewing
# - screen: 96 dpi, lower quality, smallest size
QUALITY_LEVELS = ['prepress', 'printer', 'ebook', 'screen']

# Image resolution (dpi) and JPEG quality per level. These are passed explicitly,
# so they must differ per level or every level produces the same file.
LEVEL_SETTINGS = {
    'prepress': (300, 90),
    'printer': (200, 85),
    'ebook': (150, 80),
    'screen': (96, 75),
}


def get_file_size(filepath):
    """Get file size in bytes."""
    return os.path.getsize(filepath)


def format_size(size_bytes):
    """Format size in human-readable format."""
    if size_bytes >= 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    elif size_bytes >= 1024:
        return f"{size_bytes / 1024:.2f} KB"
    return f"{size_bytes} bytes"


def compress_pdf(input_path, output_path, quality='prepress'):
    """
    Compress a PDF using Ghostscript with 300dpi high-quality compression.

    Args:
        input_path: Path to the input PDF
        output_path: Path for the compressed output PDF
        quality: Quality preset (prepress, printer, ebook, screen)

    Returns:
        True if successful, False otherwise
    """
    dpi, jpeg_q = LEVEL_SETTINGS[quality]
    cmd = [
        'gs',
        '-sDEVICE=pdfwrite',
        '-dCompatibilityLevel=1.4',
        f'-dPDFSETTINGS=/{quality}',
        # printer/ebook/screen presets convert colour. Ghostscript cannot convert
        # colour inside transparency groups and silently drops those objects
        # (photos vanished from a brochure). Leave colour as it is.
        '-sColorConversionStrategy=LeaveColorUnchanged',
        '-dNOPAUSE',
        '-dQUIET',
        '-dBATCH',
        '-dDownsampleColorImages=true',
        '-dDownsampleGrayImages=true',
        '-dDownsampleMonoImages=true',
        f'-dColorImageResolution={dpi}',
        f'-dGrayImageResolution={dpi}',
        f'-dMonoImageResolution={max(dpi, 300)}',
        '-dColorImageDownsampleType=/Bicubic',
        '-dGrayImageDownsampleType=/Bicubic',
        '-dAutoFilterColorImages=false',
        '-dColorImageFilter=/DCTEncode',
        '-dAutoFilterGrayImages=false',
        '-dGrayImageFilter=/DCTEncode',
        f'-dJPEGQ={jpeg_q}',
        f'-sOutputFile={output_path}',
        str(input_path)
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        print(f"    Timeout while compressing with {quality} settings")
        return False
    except Exception as e:
        print(f"    Error: {e}")
        return False


def count_images(filepath):
    """Count image placements with poppler's pdfimages. None if unavailable."""
    try:
        result = subprocess.run(['pdfimages', '-list', str(filepath)],
                                capture_output=True, text=True, timeout=120)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return max(len(result.stdout.splitlines()) - 2, 0)


def compress_to_target(input_path, target_size=TARGET_SIZE):
    """
    Compress a PDF to be under the target size, trying different quality levels.
    Starts with the highest quality and progressively reduces if needed.

    Args:
        input_path: Path to the input PDF
        target_size: Target size in bytes

    Returns:
        (success, output_path, final_size) tuple
    """
    input_path = Path(input_path)
    original_size = get_file_size(input_path)

    # If already under target, no compression needed
    if original_size <= target_size:
        print(f"  Already under {format_size(target_size)}, skipping.")
        return True, input_path, original_size

    original_images = count_images(input_path)
    if original_images is None:
        print("  ! pdfimages not available, image check skipped")

    # Create temp output path
    temp_output = input_path.parent / f".temp_compressed_{input_path.name}"

    # Try each quality level until we meet the target
    for quality in QUALITY_LEVELS:
        print(f"  Trying {quality} compression...")

        if compress_pdf(input_path, temp_output, quality):
            if temp_output.exists():
                new_size = get_file_size(temp_output)
                print(f"    Result: {format_size(new_size)}")

                if original_images is not None:
                    new_images = count_images(temp_output)
                    if new_images is None or new_images < original_images:
                        print(f"    ✗ Images lost ({original_images} → {new_images}), rejecting this level")
                        os.remove(temp_output)
                        continue

                if new_size <= target_size:
                    # Success! Replace original with compressed version
                    # Create backup first
                    backup_path = input_path.parent / f"{input_path.stem}_original{input_path.suffix}"
                    shutil.copy2(input_path, backup_path)

                    # Replace original
                    shutil.move(temp_output, input_path)
                    print(f"  ✓ Compressed successfully! Original backed up as: {backup_path.name}")
                    return True, input_path, new_size
                else:
                    # Not small enough, try next quality level
                    os.remove(temp_output)
            else:
                print(f"    Output file not created")
        else:
            print(f"    Compression failed")

    # Clean up temp file if exists
    if temp_output.exists():
        os.remove(temp_output)

    print(f"  ✗ Could not compress below {format_size(target_size)} even with lowest quality settings")
    return False, input_path, original_size


def parse_args(argv):
    """
    Split the command line into PDF paths and an optional target size.

    Anything that is not a .pdf path or the target flag is ignored, so flags
    meant for the other scripts in a mixed `shrink` batch do no harm.

    Returns:
        (files, target_size) tuple; target_size is in bytes
    """
    files = []
    target_size = TARGET_SIZE
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("--target-mb", "-t") and i + 1 < len(argv):
            target_size = int(float(argv[i + 1]) * 1024 * 1024)
            i += 2
            continue
        if arg.lower().endswith(".pdf"):
            files.append(Path(arg))
        i += 1
    return files, target_size


def main():
    """Compress the PDFs named on the command line, or all PDFs in the current directory."""
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0

    named_files, target_size = parse_args(sys.argv[1:])

    print("=" * 60)
    print("PDF Compression Script")
    print(f"Target: Under {format_size(target_size)}")

    if named_files:
        pdf_files = named_files
    else:
        # No files named: process the directory the script is run from
        current_dir = Path.cwd()
        print(f"Directory: {current_dir}")

        pdf_files = list(current_dir.glob("*.pdf")) + list(current_dir.glob("*.PDF"))

        # Filter out already-processed backup files
        pdf_files = [f for f in pdf_files if "_original" not in f.stem and not f.name.startswith(".")]

    print("=" * 60)

    if not pdf_files:
        print("\nNo PDF files found in the current directory.")
        return 0

    print(f"\nFound {len(pdf_files)} PDF file(s) to process:\n")

    results = {
        'already_small': [],
        'compressed': [],
        'failed': []
    }

    for pdf_file in sorted(pdf_files):
        print(f"Processing: {pdf_file.name}")

        if not pdf_file.is_file():
            print(f"  ✗ File not found: {pdf_file}\n")
            results['failed'].append((pdf_file.name, 0))
            continue

        original_size = get_file_size(pdf_file)
        print(f"  Original size: {format_size(original_size)}")

        if original_size <= target_size:
            results['already_small'].append((pdf_file.name, original_size))
            print(f"  ✓ Already under target size, skipping.\n")
            continue

        success, _, final_size = compress_to_target(pdf_file, target_size)

        if success and final_size <= target_size:
            reduction = ((original_size - final_size) / original_size) * 100
            results['compressed'].append((pdf_file.name, original_size, final_size, reduction))
        else:
            results['failed'].append((pdf_file.name, original_size))

        print()

    # Print summary
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)

    if results['already_small']:
        print(f"\n✓ Already under {format_size(target_size)} ({len(results['already_small'])} files):")
        for name, size in results['already_small']:
            print(f"  - {name}: {format_size(size)}")

    if results['compressed']:
        print(f"\n✓ Successfully compressed ({len(results['compressed'])} files):")
        for name, orig, final, reduction in results['compressed']:
            print(f"  - {name}: {format_size(orig)} → {format_size(final)} ({reduction:.1f}% reduction)")
        print("\n  Note: Original files backed up with '_original' suffix")

    if results['failed']:
        print(f"\n✗ Could not compress to target ({len(results['failed'])} files):")
        for name, size in results['failed']:
            print(f"  - {name}: {format_size(size)}")
        print(f"\n  These files may contain high-resolution images that cannot be")
        print(f"  compressed below {format_size(target_size)} without significant quality loss.")

    print()
    return 1 if results['failed'] else 0


if __name__ == "__main__":
    sys.exit(main())
