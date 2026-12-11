"""Tes untuk logika konversi Image Converter."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from converter.cli import main as cli_main
from converter.core import (
    ConversionSettings,
    collect_images,
    convert_file,
    convert_path,
    default_output_dir,
    format_bytes,
    get_format,
    prepare_image,
    resize_image,
)


def make_image(
    path: Path,
    size: tuple[int, int] = (120, 80),
    mode: str = "RGB",
    color: tuple[int, ...] | int = (200, 40, 40),
) -> Path:
    image = Image.new(mode, size, color)
    image.save(path)
    return path


def settings(tmp_path: Path, fmt: str = "jpg", **kwargs: object) -> ConversionSettings:
    options: dict[str, object] = {
        "fmt": fmt,
        "output_dir": tmp_path,
        "quality": 90,
        "overwrite": False,
        "preserve_aspect": True,
    }
    options.update(kwargs)
    return ConversionSettings(**options)  # type: ignore[arg-type]


def test_format_aliases() -> None:
    assert get_format("jpeg").key == "jpg"
    assert get_format(".PNG").key == "png"
    assert get_format("tif").key == "tiff"


def test_unknown_format_raises() -> None:
    with pytest.raises(ValueError, match="tidak didukung"):
        get_format("pdf")


def test_default_output_dir_for_file_and_folder(tmp_path: Path) -> None:
    folder = tmp_path / "gambar"
    folder.mkdir()
    file_path = make_image(tmp_path / "foto.png")
    assert default_output_dir(file_path) == tmp_path / "converted"
    assert default_output_dir(folder) == folder / "converted"


def test_resize_width_only_preserves_aspect() -> None:
    image = Image.new("RGB", (200, 100), (10, 20, 30))
    resized = resize_image(image, width=50)
    assert resized.size == (50, 25)


def test_resize_height_only_preserves_aspect() -> None:
    image = Image.new("RGB", (200, 100), (10, 20, 30))
    resized = resize_image(image, height=50)
    assert resized.size == (100, 50)


def test_resize_both_dimensions_fits_inside_box() -> None:
    image = Image.new("RGB", (200, 100), (10, 20, 30))
    resized = resize_image(image, width=100, height=100)
    assert resized.size == (100, 50)


def test_resize_without_aspect_uses_exact_dimensions() -> None:
    image = Image.new("RGB", (200, 100), (10, 20, 30))
    resized = resize_image(image, width=50, height=40, preserve_aspect=False)
    assert resized.size == (50, 40)


def test_resize_without_any_dimension_returns_original() -> None:
    image = Image.new("RGB", (200, 100), (10, 20, 30))
    assert resize_image(image) is image


def test_resize_rejects_invalid_dimension() -> None:
    image = Image.new("RGB", (20, 10), (10, 20, 30))
    with pytest.raises(ValueError, match="lebih besar dari 0"):
        resize_image(image, width=0)


def test_prepare_image_flattens_transparency_for_jpeg() -> None:
    image = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    prepared = prepare_image(image, get_format("jpg"))
    assert prepared.mode == "RGB"
    assert prepared.getpixel((5, 5)) == (255, 255, 255)


def test_convert_png_transparency_to_jpg(tmp_path: Path) -> None:
    source = tmp_path / "transparan.png"
    Image.new("RGBA", (40, 40), (0, 0, 0, 0)).save(source)

    result = convert_file(source, settings(tmp_path))

    assert result.success, result.error
    assert result.output is not None and result.output.exists()
    with Image.open(result.output) as converted:
        assert converted.mode == "RGB"
        red, green, blue = converted.convert("RGB").getpixel((0, 0))
        assert min(red, green, blue) >= 245


def test_convert_single_file_resizes_and_reports_size(tmp_path: Path) -> None:
    source = make_image(tmp_path / "foto.png", size=(200, 100))
    result = convert_file(source, settings(tmp_path, fmt="webp", width=100))

    assert result.success, result.error
    assert (result.width, result.height) == (100, 50)
    with Image.open(result.output) as converted:
        assert converted.size == (100, 50)


def test_convert_file_does_not_overwrite_source(tmp_path: Path) -> None:
    source = make_image(tmp_path / "foto.jpg")

    result = convert_file(
        source,
        settings(tmp_path, fmt="jpg", overwrite=True),
    )

    assert result.success, result.error
    assert source.exists()
    assert result.output is not None
    assert result.output.name == "foto (1).jpg"


def test_convert_file_creates_unique_name_without_overwrite(tmp_path: Path) -> None:
    source = make_image(tmp_path / "foto.png")

    first = convert_file(source, settings(tmp_path))
    second = convert_file(source, settings(tmp_path))

    assert first.success and second.success
    assert first.output is not None and second.output is not None
    assert first.output.name == "foto.jpg"
    assert second.output.name == "foto (1).jpg"


def test_convert_file_overwrite_replaces_existing(tmp_path: Path) -> None:
    source = make_image(tmp_path / "foto.png")
    output = tmp_path / "foto.jpg"
    output.write_bytes(b"placeholder")

    result = convert_file(source, settings(tmp_path, overwrite=True))

    assert result.success, result.error
    assert result.output == output
    assert output.read_bytes()[:2] == b"\xff\xd8"  # penanda JPEG


def test_convert_invalid_quality_fails(tmp_path: Path) -> None:
    source = make_image(tmp_path / "foto.png")

    result = convert_file(source, settings(tmp_path, quality=0))

    assert not result.success
    assert result.error is not None and "Kualitas" in result.error


def test_convert_unsupported_file_fails(tmp_path: Path) -> None:
    source = tmp_path / "catatan.txt"
    source.write_text("bukan gambar", encoding="utf-8")

    result = convert_file(source, settings(tmp_path))

    assert not result.success
    assert result.error is not None


def test_convert_broken_image_fails(tmp_path: Path) -> None:
    source = tmp_path / "rusak.png"
    source.write_bytes(b"ini bukan png")

    result = convert_file(source, settings(tmp_path))

    assert not result.success
    assert result.error is not None


def test_convert_folder_batch_ignores_non_images(tmp_path: Path) -> None:
    source_dir = tmp_path / "masukan"
    source_dir.mkdir()
    make_image(source_dir / "satu.png", size=(30, 30))
    make_image(source_dir / "dua.jpg", size=(40, 20))
    (source_dir / "catatan.txt").write_text("abaikan", encoding="utf-8")

    output_dir = tmp_path / "hasil"
    results = convert_path(
        source_dir,
        ConversionSettings(fmt="png", output_dir=output_dir),
    )

    assert len(results) == 2
    assert all(result.success for result in results)
    names = sorted(path.name for path in output_dir.iterdir())
    assert names == ["dua.png", "satu.png"]


def test_convert_path_reports_progress(tmp_path: Path) -> None:
    source_dir = tmp_path / "masukan"
    source_dir.mkdir()
    make_image(source_dir / "a.png")
    make_image(source_dir / "b.png")
    events: list[tuple[int, int, bool]] = []

    results = convert_path(
        source_dir,
        ConversionSettings(fmt="webp", output_dir=tmp_path / "hasil"),
        progress=lambda index, total, result: events.append(
            (index, total, result.success)
        ),
    )

    assert len(results) == 2
    assert events == [(1, 2, True), (2, 2, True)]


def test_convert_path_without_images_raises(tmp_path: Path) -> None:
    empty = tmp_path / "kosong"
    empty.mkdir()

    with pytest.raises(Exception, match="Tidak ada berkas gambar"):
        convert_path(empty, ConversionSettings(fmt="png", output_dir=tmp_path))


def test_collect_images_is_case_insensitive_and_sorted(tmp_path: Path) -> None:
    make_image(tmp_path / "B.PNG")
    make_image(tmp_path / "a.JpEg")
    (tmp_path / "x.txt").write_text("bukan gambar", encoding="utf-8")

    names = [path.name for path in collect_images(tmp_path)]

    assert names == ["a.JpEg", "B.PNG"]


def test_convert_gif_uses_first_frame(tmp_path: Path) -> None:
    source = tmp_path / "animasi.gif"
    first = Image.new("RGB", (20, 20), (255, 0, 0))
    second = Image.new("RGB", (20, 20), (0, 255, 0))
    first.save(source, save_all=True, append_images=[second], duration=100, loop=0)

    result = convert_file(source, settings(tmp_path, fmt="png"))

    assert result.success, result.error
    with Image.open(result.output) as converted:
        assert converted.size == (20, 20)


def test_convert_to_ico(tmp_path: Path) -> None:
    source = make_image(tmp_path / "logo.png", size=(64, 64))

    result = convert_file(source, settings(tmp_path, fmt="ico"))

    assert result.success, result.error
    assert result.output is not None
    with Image.open(result.output) as converted:
        assert converted.format == "ICO"
        assert max(converted.size) <= 256


def test_format_bytes() -> None:
    assert format_bytes(512) == "512 B"
    assert format_bytes(1024) == "1.0 KB"
    assert format_bytes(1536) == "1.5 KB"
    assert format_bytes(1024 * 1024) == "1.0 MB"


def test_cli_convert_single_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = make_image(tmp_path / "foto.png")
    output_dir = tmp_path / "hasil"

    exit_code = cli_main(
        [
            "convert",
            str(source),
            "--format",
            "webp",
            "--output",
            str(output_dir),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "1 berhasil" in captured.out
    assert (output_dir / "foto.webp").exists()


def test_cli_convert_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source_dir = tmp_path / "masukan"
    source_dir.mkdir()
    make_image(source_dir / "a.png")
    make_image(source_dir / "b.png")
    output_dir = tmp_path / "hasil"

    exit_code = cli_main(
        ["convert", str(source_dir), "--format", "jpg", "--output", str(output_dir)]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "2 berhasil, 0 gagal" in captured.out
    assert sorted(path.name for path in output_dir.iterdir()) == ["a.jpg", "b.jpg"]


def test_cli_missing_input_returns_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli_main(
        ["convert", str(tmp_path / "tidak-ada.png"), "--format", "jpg"]
    )

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "tidak ditemukan" in captured.err


def test_cli_empty_folder_returns_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    empty = tmp_path / "kosong"
    empty.mkdir()

    exit_code = cli_main(["convert", str(empty), "--format", "png"])

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "tidak ada berkas gambar" in captured.err.lower()
