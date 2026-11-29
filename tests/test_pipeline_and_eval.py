"""Unit tests for LocalUpscaler pipeline, quality evaluation, and setup Zip Slip guard."""

from __future__ import annotations

import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from local_upscaler.quality_eval import analyze_image_metrics, compare_upscaled_image
from scripts.setup_models import safe_extract_zip
from upscaler import LocalUpscaler


def test_upscaler_passthrough_when_source_already_meets_target(tmp_path: Path) -> None:
    in_path = tmp_path / "already_4k.png"
    Image.new("RGBA", (3840, 2160), color=(50, 100, 150, 200)).save(in_path, format="PNG")

    upscaler = LocalUpscaler(tool_dir=tmp_path)
    result, report = upscaler.upscale(in_path, target_label="4K", profile="Natural")

    assert result.size == (3840, 2160)
    assert result.mode == "RGBA"
    assert result.getpixel((0, 0))[3] == 200
    assert report.applied_target == "4K"
    assert "Passthrough" in report.engine


def test_upscaler_4k_to_2k_fallback_and_force_4k(tmp_path: Path) -> None:
    in_path = tmp_path / "small.jpg"
    Image.new("RGB", (320, 240), color=(90, 140, 180)).save(in_path, format="JPEG")

    def fake_esrgan(**kwargs: object) -> Image.Image:
        return Image.new("RGB", kwargs["target_size"], color=(90, 140, 180))  # type: ignore[arg-type]

    upscaler = LocalUpscaler(tool_dir=tmp_path)
    with patch("local_upscaler.pipeline.run_realesrgan_ncnn", side_effect=fake_esrgan):
        res_auto, rep_auto = upscaler.upscale(in_path, target_label="4K", force_4k=False, profile="Studio")
        assert rep_auto.applied_target == "2K"
        assert res_auto.size == (2560, 1920)

        res_forced, rep_forced = upscaler.upscale(in_path, target_label="4K", force_4k=True, profile="Studio")
        assert rep_forced.applied_target == "4K"
        assert res_forced.size == (3840, 2880)


def test_upscaler_raises_clear_error_when_backend_missing(tmp_path: Path) -> None:
    in_path = tmp_path / "small.png"
    Image.new("RGB", (320, 240), color=(90, 140, 180)).save(in_path, format="PNG")

    upscaler = LocalUpscaler(tool_dir=tmp_path)
    with pytest.raises(RuntimeError, match="NCNN Vulkan GPU backend is unavailable"):
        upscaler.upscale(in_path, target_label="2K", profile="Studio")


def test_quality_eval_metrics_and_comparison(tmp_path: Path) -> None:
    in_path = tmp_path / "src.png"
    out_path = tmp_path / "dst.png"
    Image.new("RGB", (128, 96), color=(110, 120, 130)).save(in_path, format="PNG")
    Image.new("RGB", (256, 192), color=(110, 120, 130)).save(out_path, format="PNG")

    metrics = analyze_image_metrics(in_path)
    assert metrics["width"] == 128
    assert "laplacian_sharpness_heuristic" in metrics

    comp = compare_upscaled_image(in_path, out_path)
    assert comp["full_reference_metrics"]["ssim_downscaled"] == 1.0  # type: ignore[index]


def test_safe_extract_zip_blocks_zip_slip(tmp_path: Path) -> None:
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../../outside.txt", "malicious")

    with pytest.raises(RuntimeError, match="Unsafe path"):
        safe_extract_zip(evil_zip, tmp_path / "extract")


def test_safe_extract_zip_rejects_corrupted_crc(tmp_path: Path) -> None:
    bad_zip = tmp_path / "bad_crc.zip"
    with zipfile.ZipFile(bad_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("hello.txt", "hello world" * 20)

    raw = bytearray(bad_zip.read_bytes())
    raw[-10] ^= 0xFF
    bad_zip.write_bytes(bytes(raw))

    with pytest.raises((RuntimeError, zipfile.BadZipFile)):
        safe_extract_zip(bad_zip, tmp_path / "extract_bad")


def test_get_app_root_frozen_and_source(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import sys

    from local_upscaler.config import get_app_root

    assert (get_app_root() / "local_upscaler").is_dir()

    fake_exe = tmp_path / "dist" / "LocalPhotoUpscaler.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_exe))
    assert get_app_root() == fake_exe.parent
