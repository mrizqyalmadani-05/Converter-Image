"""Image Converter - konversi gambar antar format dengan mudah."""

from __future__ import annotations

from .core import (
    ConversionError,
    ConversionResult,
    ConversionSettings,
    SUPPORTED_INPUT_EXTENSIONS,
    collect_images,
    convert_file,
    convert_path,
    default_output_dir,
    format_bytes,
    iter_input_files,
    prepare_image,
    resize_image,
    save_image,
    unique_output_path,
    validate_quality,
)
from .formats import (
    FORMATS,
    PRIMARY_FORMATS,
    ImageFormat,
    format_by_label,
    format_labels,
    get_format,
)

__version__ = "1.0.0"

__all__ = [
    "FORMATS",
    "PRIMARY_FORMATS",
    "SUPPORTED_INPUT_EXTENSIONS",
    "ConversionError",
    "ConversionResult",
    "ConversionSettings",
    "ImageFormat",
    "__version__",
    "collect_images",
    "convert_file",
    "convert_path",
    "default_output_dir",
    "format_by_label",
    "format_bytes",
    "format_labels",
    "get_format",
    "iter_input_files",
    "prepare_image",
    "resize_image",
    "save_image",
    "unique_output_path",
    "validate_quality",
]
