"""Unit tests for safe image loading, EXIF orientation, alpha preservation, and saving."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from local_upscaler.image_io import (
    build_unique_output_path,
    load_image_safely,
    save_output_image,
    slugify_filename_part,
    validate_input_path,
)


def test_validate_input_path_rejects_missing_empty_and_unsupported(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        validate_input_path(tmp_path / "missing.jpg")

    empty = tmp_path / "empty.jpg"
    empty.write_bytes(b"")
    with pytest.raises(ValueError, match="empty"):
        validate_input_path(empty)

    txt = tmp_path / "notes.txt"
    txt.write_text("hello", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported"):
        validate_input_path(txt)


def test_load_image_safely_rejects_corrupted_file(tmp_path: Path) -> None:
    corrupt = tmp_path / "broken.png"
    corrupt.write_bytes(b"not-a-real-png")
    with pytest.raises(ValueError, match="corrupted or invalid"):
        load_image_safely(corrupt)


def test_load_image_safely_applies_exif_orientation(tmp_path: Path) -> None:
    # Create a 40x20 image with EXIF Orientation=6 (90 deg CW -> should become 20x40).
    img = Image.new("RGB", (40, 20), color=(255, 0, 0))
    exif = Image.Exif()
    exif[274] = 6
    path = tmp_path / "rotated.jpg"
    img.save(path, format="JPEG", exif=exif)

    loaded = load_image_safely(path)
    assert loaded.rgb.size == (20, 40)


def test_load_and_save_preserves_alpha_png(tmp_path: Path) -> None:
    rgba = Image.new("RGBA", (32, 32), color=(10, 20, 30, 128))
    in_path = tmp_path / "transparent.png"
    rgba.save(in_path, format="PNG")

    loaded = load_image_safely(in_path)
    assert loaded.alpha is not None
    assert loaded.rgb.mode == "RGB"

    rebuilt = loaded.rgb.convert("RGBA")
    rebuilt.putalpha(loaded.alpha)
    out_path = tmp_path / "out.png"
    save_output_image(rebuilt, out_path)

    with Image.open(out_path) as check:
        assert check.mode == "RGBA"
        assert check.getpixel((0, 0))[3] == 128


def test_slugify_and_unique_output_path(tmp_path: Path) -> None:
    assert slugify_filename_part("Eski Fotoğraf") == "eski-fotograf"
    assert slugify_filename_part("Güçlü Restore") == "guclu-restore"
    assert slugify_filename_part("../bad:name*") == "badname"

    first = build_unique_output_path(tmp_path, "photo_2k", ".jpg")
    assert first.name == "photo_2k.jpg"
    first.write_bytes(b"x")

    second = build_unique_output_path(tmp_path, "photo_2k", ".jpg")
    assert second.name == "photo_2k_2.jpg"
