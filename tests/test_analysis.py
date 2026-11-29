"""Unit tests for image analysis, sharpness, scene detection, and target sizing."""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from local_upscaler.analysis import (
    analyze_image_quality,
    calculate_target_size,
    compute_laplacian_sharpness,
    detect_faces,
    detect_scene,
    load_face_cascade,
    resolve_profile,
)
from local_upscaler.config import normalize_profile_name


def test_calculate_target_size_preserves_aspect_ratio() -> None:
    assert calculate_target_size((1280, 720), 2560) == (2560, 1440)
    assert calculate_target_size((720, 1280), 2560) == (1440, 2560)
    assert calculate_target_size((1000, 1000), 3840) == (3840, 3840)


def test_calculate_target_size_does_not_shrink_larger_source() -> None:
    assert calculate_target_size((4000, 3000), 2560) == (4000, 3000)
    assert calculate_target_size((3840, 2160), 3840) == (3840, 2160)


def test_calculate_target_size_rejects_invalid_dimensions() -> None:
    with pytest.raises(ValueError):
        calculate_target_size((0, 100), 2560)


def test_laplacian_sharpness_distinguishes_sharp_vs_flat() -> None:
    flat = Image.new("RGB", (128, 128), color=(128, 128, 128))
    checker = np.zeros((128, 128, 3), dtype=np.uint8)
    checker[::2, ::2] = 255
    checker[1::2, 1::2] = 255
    sharp = Image.fromarray(checker, mode="RGB")

    assert compute_laplacian_sharpness(sharp) > compute_laplacian_sharpness(flat)


def test_analyze_image_quality_recommends_4k_only_for_large_sharp_sources() -> None:
    small = Image.new("RGB", (640, 480), color=(100, 120, 140))
    rec_small, _ = analyze_image_quality(small)
    assert rec_small == "2K"

    arr = np.zeros((1600, 1600, 3), dtype=np.uint8)
    arr[::2, ::2] = 255
    large_sharp = Image.fromarray(arr, mode="RGB")
    rec_large, score = analyze_image_quality(large_sharp)
    assert rec_large == "4K"
    assert score >= 120.0


def test_detect_scene_classifications() -> None:
    dark = Image.new("RGB", (100, 100), color=(20, 20, 20))
    assert detect_scene(dark) in ("low_light", "old_photo")

    bright_low_contrast = Image.new("RGB", (100, 100), color=(230, 225, 220))
    assert detect_scene(bright_low_contrast) in ("overexposed", "old_photo")

    # Vivid colorful gradient with contrast should be 'general'.
    x = np.linspace(0, 255, 128, dtype=np.uint8)
    r = np.tile(x, (128, 1))
    g = np.tile(x[::-1], (128, 1))
    b = np.full((128, 128), 40, dtype=np.uint8)
    vivid = Image.fromarray(np.stack([r, g, b], axis=2), mode="RGB")
    assert detect_scene(vivid) == "general"


def test_resolve_profile_and_normalization() -> None:
    assert normalize_profile_name("Otomatik") == "Auto"
    assert normalize_profile_name("Dogal") == "Natural"
    assert normalize_profile_name("Güçlü Restore") == "Strong Restore"
    assert resolve_profile("Auto", "old_photo") == "Old Photo"
    assert resolve_profile("Auto", "general") == "Studio"
    assert resolve_profile("Auto", "portrait") == "Natural"
    assert resolve_profile("Strong Restore", "portrait") == "Strong Restore"


def test_face_cascade_loads_from_unicode_and_space_path(tmp_path: Path) -> None:
    import cv2

    src_xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    unicode_dir = tmp_path / "test_ıüşöç space"
    unicode_dir.mkdir(parents=True)
    dst_xml = unicode_dir / "haarcascade_frontalface_default.xml"
    shutil.copy2(src_xml, dst_xml)

    classifier = load_face_cascade(dst_xml)
    assert classifier is not None
    assert not classifier.empty()

    img = Image.new("RGB", (128, 128), color=(120, 120, 120))
    assert detect_faces(img, cascade_path=dst_xml) == 0
