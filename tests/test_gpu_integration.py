"""Optional GPU integration test requiring local NCNN Vulkan binaries and a Vulkan GPU."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from local_upscaler.gpu_backend import discover_backend_paths, has_realesrgan
from local_upscaler.pipeline import LocalUpscaler

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.gpu
def test_real_ncnn_vulkan_upscale(tmp_path: Path) -> None:
    paths = discover_backend_paths(ROOT / "tools")
    if not has_realesrgan(paths):
        pytest.skip("Real-ESRGAN NCNN Vulkan binaries not installed in tools/realesrgan.")

    in_path = tmp_path / "synthetic.png"
    arr = np.zeros((160, 120, 3), dtype=np.uint8)
    arr[20:140, 20:100] = (120, 180, 210)
    Image.fromarray(arr, mode="RGB").save(in_path, format="PNG")

    upscaler = LocalUpscaler(tool_dir=ROOT / "tools")
    result, report = upscaler.upscale(in_path, target_label="2K", profile="Studio")

    assert result.size == (1920, 2560)
    assert "NCNN Vulkan" in report.engine
