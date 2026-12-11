"""Mode command line untuk Image Converter."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .core import (
    ConversionError,
    ConversionResult,
    ConversionSettings,
    collect_images,
    convert_file,
    default_output_dir,
    format_bytes,
    get_format,
)
from .formats import PRIMARY_FORMATS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Konversi gambar antar format, ubah ukuran, dan proses banyak file sekaligus.",
        epilog=(
            "Contoh:\n"
            "  python main.py convert foto.png --format webp\n"
            "  python main.py convert foto.jpg --format jpg --quality 85 --width 1024\n"
            "  python main.py convert ./gambar --format png --output ./hasil"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"Image Converter {__version__}")

    subparsers = parser.add_subparsers(dest="command", metavar="perintah")

    convert = subparsers.add_parser(
        "convert",
        help="konversi file atau folder gambar",
        description="Konversi satu berkas atau seluruh gambar di dalam folder.",
    )
    convert.add_argument("input", help="berkas gambar atau folder yang akan dikonversi")
    convert.add_argument(
        "--format",
        "-f",
        required=True,
        metavar="FORMAT",
        help="format tujuan: " + ", ".join(fmt.key for fmt in PRIMARY_FORMATS),
    )
    convert.add_argument(
        "--output",
        "-o",
        type=Path,
        metavar="FOLDER",
        help="folder hasil konversi (bawaan: folder yang sama dengan sumber)",
    )
    convert.add_argument(
        "--quality",
        "-q",
        type=int,
        default=90,
        metavar="1-100",
        help="kualitas kompresi untuk JPG/WebP (bawaan: 90)",
    )
    convert.add_argument("--width", "-W", type=int, metavar="PX", help="lebar gambar dalam piksel")
    convert.add_argument("--height", "-H", type=int, metavar="PX", help="tinggi gambar dalam piksel")
    convert.add_argument(
        "--overwrite",
        action="store_true",
        help="timpa berkas yang sudah ada (nama unik dipakai jika tidak diaktifkan)",
    )
    convert.add_argument(
        "--no-aspect",
        action="store_true",
        help="jangan pertahankan rasio aspek saat mengubah ukuran",
    )
    return parser


def _validate_args(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if not 1 <= args.quality <= 100:
        parser.error("--quality harus berada di antara 1 dan 100.")
    if args.width is not None and args.width < 1:
        parser.error("--width harus lebih besar dari 0.")
    if args.height is not None and args.height < 1:
        parser.error("--height harus lebih besar dari 0.")


def _print_result(index: int, total: int, result: ConversionResult) -> None:
    if result.success and result.output is not None:
        print(
            f"[{index}/{total}] OK    {result.source.name} -> {result.output.name} "
            f"({format_bytes(result.source_bytes)} -> {format_bytes(result.output_bytes)})"
        )
    else:
        print(f"[{index}/{total}] GAGAL {result.source.name}: {result.error}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command != "convert":
        parser.print_help()
        return 0

    _validate_args(parser, args)

    try:
        output_format = get_format(args.format)
    except ValueError as exc:
        parser.error(str(exc))
        return 2  # pragma: no cover - parser.error sudah keluar

    source = Path(args.input).expanduser()
    if not source.exists():
        print(f"Error: berkas atau folder tidak ditemukan: {source}", file=sys.stderr)
        return 2

    files = collect_images(source)
    if not files:
        print(
            "Error: tidak ada berkas gambar yang ditemukan. "
            "Format input yang didukung: JPG, PNG, WebP, BMP, GIF, TIFF, ICO.",
            file=sys.stderr,
        )
        return 2

    output_dir = Path(args.output).expanduser() if args.output else default_output_dir(source)

    settings = ConversionSettings(
        fmt=output_format.key,
        output_dir=output_dir,
        quality=args.quality,
        width=args.width,
        height=args.height,
        overwrite=args.overwrite,
        preserve_aspect=not args.no_aspect,
    )

    print(f"Mengonversi {len(files)} berkas ke {output_format.label}...")
    print(f"Folder output: {output_dir}")

    berhasil = 0
    gagal = 0
    try:
        for index, file_path in enumerate(files, start=1):
            result = convert_file(file_path, settings)
            _print_result(index, len(files), result)
            if result.success:
                berhasil += 1
            else:
                gagal += 1
    except KeyboardInterrupt:
        print("\nDibatalkan oleh pengguna.", file=sys.stderr)
        return 130
    except ConversionError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print()
    print(f"Selesai: {berhasil} berhasil, {gagal} gagal.")
    return 0 if gagal == 0 else 1
