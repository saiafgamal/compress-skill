#!/usr/bin/env python3
"""
EPUB Compressor
Compresses EPUB files by:
1. Optimizing images (reducing quality/size)
2. Repackaging with maximum ZIP compression
"""

import zipfile
import os
import sys
import tempfile
import shutil
from pathlib import Path

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def compress_image(image_path: Path, quality: int = 75) -> bytes:
    """Compress an image and return the compressed bytes."""
    with Image.open(image_path) as img:
        # Convert to RGB if necessary (for JPEG)
        if img.mode in ('RGBA', 'P'):
            # Keep PNG for images with transparency
            if img.mode == 'RGBA' and img.split()[3].getextrema()[0] < 255:
                # Has actual transparency, keep as PNG but optimize
                from io import BytesIO
                buffer = BytesIO()
                img.save(buffer, format='PNG', optimize=True)
                return buffer.getvalue()
            img = img.convert('RGB')
        
        from io import BytesIO
        buffer = BytesIO()
        
        # Determine format based on original
        if image_path.suffix.lower() in ('.jpg', '.jpeg'):
            img.save(buffer, format='JPEG', quality=quality, optimize=True)
        elif image_path.suffix.lower() == '.png':
            img.save(buffer, format='PNG', optimize=True)
        else:
            # Default to JPEG for other formats
            img.save(buffer, format='JPEG', quality=quality, optimize=True)
        
        return buffer.getvalue()


def compress_epub(input_path: str, output_path: str = None, image_quality: int = 75) -> dict:
    """
    Compress an EPUB file.
    
    Args:
        input_path: Path to the input EPUB file
        output_path: Path for the compressed output (default: adds '_compressed' suffix)
        image_quality: JPEG quality for image compression (1-100, default 75)
    
    Returns:
        dict with compression statistics
    """
    input_path = Path(input_path)
    
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    
    if not input_path.suffix.lower() == '.epub':
        raise ValueError("Input file must be an EPUB file")
    
    if output_path is None:
        output_path = input_path.parent / f"{input_path.stem}_compressed.epub"
    else:
        output_path = Path(output_path)
    
    original_size = input_path.stat().st_size
    
    # Create a temporary directory to extract the EPUB
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        
        # Extract the EPUB
        with zipfile.ZipFile(input_path, 'r') as zip_ref:
            zip_ref.extractall(temp_path)
        
        images_compressed = 0
        images_skipped = 0
        
        # Compress images if PIL is available
        if HAS_PIL:
            image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
            for file_path in temp_path.rglob('*'):
                if file_path.suffix.lower() in image_extensions:
                    try:
                        original_img_size = file_path.stat().st_size
                        compressed_data = compress_image(file_path, image_quality)
                        
                        # Only save if smaller
                        if len(compressed_data) < original_img_size:
                            with open(file_path, 'wb') as f:
                                f.write(compressed_data)
                            images_compressed += 1
                        else:
                            images_skipped += 1
                    except Exception as e:
                        print(f"Warning: Could not compress {file_path.name}: {e}")
                        images_skipped += 1
        
        # Repackage the EPUB with maximum compression
        # EPUB spec requires mimetype to be first and uncompressed
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as zip_out:
            # Add mimetype first, uncompressed (EPUB requirement)
            mimetype_path = temp_path / 'mimetype'
            if mimetype_path.exists():
                zip_out.write(mimetype_path, 'mimetype', compress_type=zipfile.ZIP_STORED)
            
            # Add all other files with compression
            for file_path in temp_path.rglob('*'):
                if file_path.is_file() and file_path.name != 'mimetype':
                    arcname = file_path.relative_to(temp_path)
                    zip_out.write(file_path, arcname, compress_type=zipfile.ZIP_DEFLATED)
    
    compressed_size = output_path.stat().st_size
    reduction = ((original_size - compressed_size) / original_size) * 100
    
    return {
        'original_size': original_size,
        'compressed_size': compressed_size,
        'reduction_percent': reduction,
        'images_compressed': images_compressed,
        'images_skipped': images_skipped,
        'output_path': str(output_path)
    }


def format_size(size_bytes: int) -> str:
    """Format bytes to human-readable size."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} TB"


def parse_options(args):
    """
    Read the optional [output.epub] [image_quality] that follow the input path.

    The output must end in .epub and the quality must be a whole number right
    after it. Anything else is ignored, so flags meant for the other scripts in
    a mixed `shrink` batch (such as `-c 23`) are not taken as an output path.

    Returns:
        (output_file, image_quality) tuple; output_file is None when not given
    """
    output_file = None
    image_quality = 75
    if args and args[0].lower().endswith('.epub'):
        output_file = args[0]
        if len(args) > 1 and args[1].isdigit():
            image_quality = int(args[1])
    return output_file, image_quality


def main():
    if len(sys.argv) < 2:
        print("Usage: python compress_epub.py <input.epub> [output.epub] [image_quality]")
        print("\nOptions:")
        print("  input.epub     - Path to the EPUB file to compress")
        print("  output.epub    - Output path (optional, default: input_compressed.epub)")
        print("  image_quality  - JPEG quality 1-100 (optional, default: 75)")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file, image_quality = parse_options(sys.argv[2:])
    
    if not HAS_PIL:
        print("Note: Pillow not installed. Image compression disabled.")
        print("Install with: pip install Pillow")
        print()
    
    print(f"Compressing: {input_file}")
    print(f"Image quality: {image_quality}")
    print()
    
    try:
        result = compress_epub(input_file, output_file, image_quality)
        
        print("Compression complete!")
        print(f"  Original size:   {format_size(result['original_size'])}")
        print(f"  Compressed size: {format_size(result['compressed_size'])}")
        print(f"  Reduction:       {result['reduction_percent']:.1f}%")
        if HAS_PIL:
            print(f"  Images compressed: {result['images_compressed']}")
            print(f"  Images skipped:    {result['images_skipped']}")
        print(f"  Output: {result['output_path']}")
        
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
