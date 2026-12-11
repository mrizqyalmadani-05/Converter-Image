"""Daftar format gambar yang didukung oleh Image Converter."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ImageFormat:
    """Deskripsi satu format output."""

    key: str
    label: str
    extension: str
    pillow_name: str
    supports_quality: bool = False
    supports_alpha: bool = True
    aliases: tuple[str, ...] = ()


_PRIMARY: tuple[ImageFormat, ...] = (
    ImageFormat(
        "jpg",
        "JPG / JPEG",
        ".jpg",
        "JPEG",
        supports_quality=True,
        supports_alpha=False,
        aliases=("jpeg",),
    ),
    ImageFormat("png", "PNG", ".png", "PNG"),
    ImageFormat("webp", "WebP", ".webp", "WEBP", supports_quality=True),
    ImageFormat("bmp", "BMP", ".bmp", "BMP", supports_alpha=False),
    ImageFormat("gif", "GIF", ".gif", "GIF"),
    ImageFormat("tiff", "TIFF", ".tiff", "TIFF", aliases=("tif",)),
    ImageFormat("ico", "ICO", ".ico", "ICO"),
)

#: Semua format yang bisa dipilih, urut sesuai daftar di atas.
PRIMARY_FORMATS: tuple[ImageFormat, ...] = _PRIMARY

#: Peta nama/alias format -> ImageFormat.
FORMATS: dict[str, ImageFormat] = {}


def _register(fmt: ImageFormat) -> None:
    FORMATS[fmt.key] = fmt
    for alias in fmt.aliases:
        FORMATS[alias] = fmt


for _format in _PRIMARY:
    _register(_format)


def get_format(name: str) -> ImageFormat:
    """Kembalikan :class:`ImageFormat` dari nama atau alias.

    ``"jpeg"``, ``".JPG"``, dan ``"jpg"`` semuanya menghasilkan format JPG.
    """

    key = str(name).strip().lower().lstrip(".")
    try:
        return FORMATS[key]
    except KeyError:
        pilihan = ", ".join(fmt.key for fmt in _PRIMARY)
        raise ValueError(
            f"Format '{name}' tidak didukung. Pilihan yang tersedia: {pilihan}."
        ) from None


def format_labels() -> list[str]:
    """Label format untuk ditampilkan pada combobox GUI."""

    return [fmt.label for fmt in _PRIMARY]


def format_by_label(label: str) -> ImageFormat:
    """Cari format berdasarkan label tampilan (mis. ``"JPG / JPEG"``)."""

    for fmt in _PRIMARY:
        if fmt.label == label:
            return fmt
    # Pengguna bisa saja mengetik nama format langsung.
    return get_format(label)
