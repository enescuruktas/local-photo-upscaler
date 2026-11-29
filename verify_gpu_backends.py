"""Standalone GPU backend verification script using a synthetic test image."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image

from local_upscaler.gpu_monitor import read_windows_gpu_metrics
from local_upscaler.pipeline import LocalUpscaler


def _create_synthetic_image(path: Path, size: tuple[int, int] = (320, 240)) -> None:
    """Create a deterministic synthetic RGB test image."""
    w, h = size
    x = np.linspace(0, 255, w, dtype=np.uint8)
    y = np.linspace(0, 255, h, dtype=np.uint8)
    xv, yv = np.meshgrid(x, y)
    arr = np.stack([xv, yv, ((xv.astype(np.uint16) + yv.astype(np.uint16)) // 2).astype(np.uint8)], axis=2)
    Image.fromarray(arr, mode="RGB").save(path, format="PNG")


def main() -> int:
    """Run a 2K upscale via NCNN Vulkan and print JSON verification summary."""
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp_dir = Path(tmp_name)
        input_path = tmp_dir / "synthetic_input.png"
        output_path = tmp_dir / "synthetic_output.png"
        _create_synthetic_image(input_path)

        os.environ["LPU_GPU_BACKEND"] = "ncnn"
        upscaler = LocalUpscaler()
        started = time.time()
        try:
            result, report = upscaler.upscale(input_path, target_label="2K", profile="Natural")
            result.save(output_path, format="PNG")
            metrics = read_windows_gpu_metrics()
            payload = {
                "status": "ok",
                "engine": report.engine,
                "source_size": list(report.source_size),
                "output_size": list(report.output_size),
                "duration_sec": round(time.time() - started, 2),
                "windows_gpu_sample": {
                    "engine_util_pct": metrics[0] if metrics else None,
                    "dedicated_vram_mb": metrics[1] if metrics else None,
                },
            }
            print(json.dumps(payload, indent=2))
            return 0
        except Exception as exc:
            payload = {
                "status": "failed",
                "error": str(exc),
                "duration_sec": round(time.time() - started, 2),
            }
            print(json.dumps(payload, indent=2), file=sys.stderr)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
