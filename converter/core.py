"""Logika inti konversi, resize, dan batch untuk Image Converter."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

from PIL import Image, ImageOps, UnidentifiedImageError

from .formats import ImageFormat, get_format

#: Ekstensi input yang dikenali (huruf kecil, termasuk titik).
SUPPORTED_INPUT_EXTENSIONS = frozenset(
    {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".bmp",
        ".gif",
        ".tif",
        ".tiff",
        ".ico",
    }
)

#: Ukuran standar yang dibuat saat menyimpan file ICO.
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)

#: Callback progres: (nomor_file, total_file, hasil).
ProgressCallback = Callable[[int, int, "ConversionResult"], None]


class ConversionError(Exception):
    """Kesalahan yang bisa ditampilkan langsung ke pengguna."""


@dataclass(frozen=True)
class ConversionSettings:
    """Pengaturan yang dipakai untuk satu operasi konversi."""

    fmt: str
    output_dir: Path
    quality: int = 90
    width: int | None = None
    height: int | None = None
    overwrite: bool = False
    preserve_aspect: bool = True

    def format(self) -> ImageFormat:
        return get_format(self.fmt)


@dataclass
class ConversionResult:
    """Hasil konversi satu berkas."""

    source: Path
    output: Path | None
    success: bool
    error: str | None = None
    source_bytes: int = 0
    output_bytes: int = 0
    width: int | None = None
    height: int | None = None


def validate_quality(quality: int) -> int:
    """Pastikan kualitas berada pada rentang 1-100."""

    try:
        value = int(quality)
    except (TypeError, ValueError):
        raise ValueError("Kualitas harus berupa angka 1-100.") from None
    if not 1 <= value <= 100:
        raise ValueError("Kualitas harus berada di antara 1 dan 100.")
    return value


def _validate_dimension(value: int | None, name: str) -> int | None:
    if value is None:
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} harus berupa angka.") from None
    if number < 1:
        raise ValueError(f"{name} harus lebih besar dari 0.")
    return number


def resize_image(
    image: Image.Image,
    width: int | None = None,
    height: int | None = None,
    preserve_aspect: bool = True,
) -> Image.Image:
    """Ubah ukuran gambar.

    Dengan ``preserve_aspect=True``:

    * hanya ``width`` diisi -> tinggi dihitung otomatis;
    * hanya ``height`` diisi -> lebar dihitung otomatis;
    * keduanya diisi -> gambar dimuat pas di dalam kotak ``width x height``.

    Dengan ``preserve_aspect=False`` dimensi yang diisi dipakai apa adanya.
    """

    width = _validate_dimension(width, "Lebar")
    height = _validate_dimension(height, "Tinggi")

    if width is None and height is None:
        return image

    original_width, original_height = image.size

    if not preserve_aspect:
        new_width = width or original_width
        new_height = height or original_height
    elif width is not None and height is not None:
        scale = min(width / original_width, height / original_height)
        new_width = max(1, round(original_width * scale))
        new_height = max(1, round(original_height * scale))
    elif width is not None:
        scale = width / original_width
        new_width = max(1, int(width))
        new_height = max(1, round(original_height * scale))
    else:  # hanya tinggi
        scale = int(height) / original_height  # type: ignore[arg-type]
        new_width = max(1, round(original_width * scale))
        new_height = max(1, int(height))  # type: ignore[arg-type]

    if (new_width, new_height) == (original_width, original_height):
        return image

    return image.resize((new_width, new_height), Image.Resampling.LANCZOS)


def _has_alpha(image: Image.Image) -> bool:
    if image.mode in {"RGBA", "LA", "PA"}:
        return True
    return image.mode == "P" and "transparency" in image.info


def _flatten_alpha(image: Image.Image, background: tuple[int, int, int] = (255, 255, 255)) -> Image.Image:
    """Tempelkan gambar transparan di atas latar berwarna solid."""

    rgba = image.convert("RGBA")
    canvas = Image.new("RGBA", rgba.size, background + (255,))
    canvas.alpha_composite(rgba)
    return canvas.convert("RGB")


def prepare_image(image: Image.Image, fmt: ImageFormat) -> Image.Image:
    """Sesuaikan mode warna agar cocok dengan format tujuan."""

    has_alpha = _has_alpha(image)

    if fmt.key == "gif":
        if has_alpha:
            image = _flatten_alpha(image)
        return image.convert("P", palette=Image.Palette.ADAPTIVE, colors=256)

    if not fmt.supports_alpha and has_alpha:
        return _flatten_alpha(image)

    if fmt.supports_alpha and has_alpha:
        return image.convert("RGBA")

    if image.mode in {"L", "RGB"}:
        return image

    return image.convert("RGB")


def _ico_sizes(image: Image.Image) -> list[tuple[int, int]]:
    max_side = max(image.size)
    sizes = [size for size in ICO_SIZES if size <= max_side]
    if not sizes:
        sizes = [max(1, min(max_side, 16))]
    return [(size, size) for size in sizes]


def save_image(
    image: Image.Image,
    destination: Path,
    fmt: ImageFormat,
    quality: int = 90,
) -> None:
    """Simpan ``image`` ke ``destination`` sesuai format."""

    params: dict[str, object] = {}

    if fmt.key == "jpg":
        params.update(quality=validate_quality(quality), optimize=True, progressive=True)
    elif fmt.key == "webp":
        params.update(quality=validate_quality(quality), method=4)
    elif fmt.key == "png":
        params.update(optimize=True)
    elif fmt.key == "tiff":
        params.update(compression="tiff_deflate")
    elif fmt.key == "ico":
        params.update(sizes=_ico_sizes(image))

    image.save(destination, format=fmt.pillow_name, **params)


def unique_output_path(path: Path, overwrite: bool) -> Path:
    """Buat nama unik jika berkas tujuan sudah ada dan tidak boleh ditimpa."""

    path = Path(path)
    if overwrite or not path.exists():
        return path

    counter = 1
    while True:
        candidate = path.with_name(f"{path.stem} ({counter}){path.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def iter_input_files(source: Path | str) -> list[Path]:
    """Kumpulkan berkas gambar dari sebuah file atau folder (tidak rekursif)."""

    source = Path(source)
    if source.is_file():
        return [source] if source.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS else []
    if source.is_dir():
        files = [
            entry
            for entry in source.iterdir()
            if entry.is_file() and entry.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS
        ]
        return sorted(files, key=lambda item: item.name.lower())
    return []


# Nama lain yang lebih deskriptif untuk dipakai GUI/CLI.
collect_images = iter_input_files


def default_output_dir(source: Path | str) -> Path:
    """Folder output bawaan untuk sebuah input."""

    source = Path(source)
    if source.is_dir():
        return source / "converted"
    return source.parent / "converted"


def convert_file(
    source: Path | str,
    settings: ConversionSettings,
) -> ConversionResult:
    """Konversi satu berkas. Kesalahan dikembalikan sebagai hasil gagal."""

    source = Path(source)
    fmt = settings.format()
    result = ConversionResult(source=source, output=None, success=False)

    try:
        if not source.is_file():
            raise ConversionError(f"Berkas tidak ditemukan: {source}")

        validate_quality(settings.quality)
        _validate_dimension(settings.width, "Lebar")
        _validate_dimension(settings.height, "Tinggi")

        result.source_bytes = source.stat().st_size

        with Image.open(source) as opened:
            opened.seek(0)  # ambil frame pertama untuk GIF/TIFF animasi
            opened.load()
            image = ImageOps.exif_transpose(opened)
            if image is opened:
                image = opened.copy()

        image = resize_image(
            image,
            settings.width,
            settings.height,
            preserve_aspect=settings.preserve_aspect,
        )
        image = prepare_image(image, fmt)

        output_dir = Path(settings.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        destination = output_dir / f"{source.stem}{fmt.extension}"
        destination = unique_output_path(destination, settings.overwrite)

        # Jangan pernah menimpa berkas sumber itu sendiri.
        try:
            if destination.resolve() == source.resolve():
                destination = unique_output_path(destination, overwrite=False)
        except OSError:
            pass

        save_image(image, destination, fmt, settings.quality)

        result.output = destination
        result.success = True
        result.width, result.height = image.size
        result.output_bytes = destination.stat().st_size
        return result

    except UnidentifiedImageError:
        result.error = "Berkas bukan gambar yang didukung."
    except (ConversionError, ValueError) as exc:
        result.error = str(exc)
    except PermissionError:
        result.error = "Tidak memiliki izin untuk menulis berkas tujuan."
    except OSError as exc:
        result.error = f"Gagal memproses berkas: {exc}"
    except Exception as exc:  # pragma: no cover - jaring pengaman terakhir
        result.error = f"Terjadi kesalahan tak terduga: {exc}"

    return result


def convert_path(
    source: Path | str,
    settings: ConversionSettings,
    progress: ProgressCallback | None = None,
) -> list[ConversionResult]:
    """Konversi satu berkas atau seluruh gambar di dalam folder."""

    files = iter_input_files(source)
    if not files:
        raise ConversionError(
            "Tidak ada berkas gambar yang ditemukan. "
            "Format yang didukung: JPG, PNG, WebP, BMP, GIF, TIFF, ICO."
        )

    results: list[ConversionResult] = []
    total = len(files)
    for index, file_path in enumerate(files, start=1):
        result = convert_file(file_path, settings)
        results.append(result)
        if progress is not None:
            progress(index, total, result)
    return results


def format_bytes(value: int) -> str:
    """Format ukuran byte menjadi teks yang mudah dibaca."""

    size = float(max(0, value))
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            if unit == "B":
                return f"{size:.0f} {unit}"
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"
