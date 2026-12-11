#!/usr/bin/env python3
"""Membangun ImageConverter.exe dan ImageConverterCLI.exe dengan PyInstaller.

Jalankan dari root proyek:

    python build_exe.py

Hasil build ada di folder ``dist/``:

* ``ImageConverter.exe``    - aplikasi GUI (tanpa jendela konsol)
* ``ImageConverterCLI.exe`` - versi command line (dengan konsol)
"""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
ASSETS = BUILD / "assets"


def create_icon() -> Path:
    """Buat ikon aplikasi (.ico) dengan Pillow."""

    from PIL import Image, ImageDraw

    size = 256
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Latar kotak membulat dengan gradasi teal.
    for y in range(size):
        ratio = y / (size - 1)
        red = round(17 + (15 - 17) * ratio)
        green = round(94 + (118 - 94) * ratio)
        blue = round(89 + (110 - 89) * ratio)
        draw.line([(0, y), (size, y)], fill=(red, green, blue, 255))

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=56, fill=255)
    image.putalpha(mask)

    # Kartu foto putih.
    draw.rounded_rectangle((44, 58, 212, 198), radius=22, fill=(255, 255, 255, 255))

    # Langit dan pemandangan di dalam kartu.
    draw.rounded_rectangle((58, 72, 198, 160), radius=12, fill=(204, 251, 241, 255))
    draw.ellipse((156, 84, 184, 112), fill=(250, 204, 21, 255))
    draw.polygon([(58, 160), (104, 108), (138, 160)], fill=(15, 118, 110, 255))
    draw.polygon([(104, 160), (154, 116), (198, 160)], fill=(13, 148, 136, 255))

    # Dua panah melingkar kecil di bagian bawah kartu.
    arrow = (15, 118, 110, 255)
    draw.arc((88, 160, 128, 186), start=200, end=340, fill=arrow, width=8)
    draw.polygon([(126, 158), (136, 176), (116, 174)], fill=arrow)
    draw.arc((128, 160, 168, 186), start=20, end=160, fill=arrow, width=8)
    draw.polygon([(130, 188), (120, 170), (140, 172)], fill=arrow)

    ASSETS.mkdir(parents=True, exist_ok=True)
    icon_path = ASSETS / "icon.ico"
    image.save(
        icon_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return icon_path


def create_version_file() -> Path:
    """Buat metadata versi untuk properti file Windows."""

    content = textwrap.dedent(
        """
        VSVersionInfo(
          ffi=FixedFileInfo(
            filevers=(1, 0, 0, 0),
            prodvers=(1, 0, 0, 0),
            mask=0x3f,
            flags=0x0,
            OS=0x40004,
            fileType=0x1,
            subtype=0x0,
            date=(0, 0)
          ),
          kids=[
            StringFileInfo([
              StringTable(
                '040904B0',
                [
                  StringStruct('CompanyName', 'Image Converter'),
                  StringStruct('FileDescription', 'Image Converter'),
                  StringStruct('FileVersion', '1.0.0'),
                  StringStruct('InternalName', 'ImageConverter'),
                  StringStruct('OriginalFilename', 'ImageConverter.exe'),
                  StringStruct('ProductName', 'Image Converter'),
                  StringStruct('ProductVersion', '1.0.0')
                ]
              )
            ]),
            VarFileInfo([VarStruct('Translation', [1033, 1200])])
          ]
        )
        """
    ).strip() + "\n"

    ASSETS.mkdir(parents=True, exist_ok=True)
    version_path = ASSETS / "version_info.txt"
    version_path.write_text(content, encoding="utf-8")
    return version_path


def build(name: str, *, windowed: bool, icon: Path, version_file: Path) -> None:
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        name,
        "--icon",
        str(icon),
        "--version-file",
        str(version_file),
        "--collect-all",
        "tkinterdnd2",
        "--distpath",
        str(DIST),
        "--workpath",
        str(BUILD / "work"),
        "--specpath",
        str(BUILD),
        str(ROOT / "main.py"),
    ]
    command.append("--windowed" if windowed else "--console")

    print(f"\n=== Membangun {name}.exe ===")
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)

    icon = create_icon()
    version_file = create_version_file()

    build("ImageConverter", windowed=True, icon=icon, version_file=version_file)
    build("ImageConverterCLI", windowed=False, icon=icon, version_file=version_file)

    print("\nSelesai. Berkas executable:")
    for name in ("ImageConverter.exe", "ImageConverterCLI.exe"):
        path = DIST / name
        print(f"  {path}  ({path.stat().st_size / (1024 * 1024):.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
