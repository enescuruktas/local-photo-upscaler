"""Desktop application entry point for Local Photo Upscaler."""

from __future__ import annotations

import sys
from pathlib import Path

from local_upscaler.config import get_app_root
from local_upscaler.image_io import save_output_image
from local_upscaler.pipeline import LocalUpscaler
from local_upscaler.ui import UpscalerApp
from local_upscaler.ui import main as ui_main

__all__ = ["UpscalerApp", "main"]


def main() -> None:
    """Launch the desktop UI, or run CLI utility flags if requested."""
    if len(sys.argv) >= 2 and sys.argv[1] == "--setup-models":
        from scripts.setup_models import setup_realesrgan, setup_realsr

        tools_dir = get_app_root() / "tools"
        tools_dir.mkdir(parents=True, exist_ok=True)
        setup_realesrgan(tools_dir)
        setup_realsr(tools_dir)
        return

    if len(sys.argv) == 4 and sys.argv[1] == "--verify-upscale":
        upscaler = LocalUpscaler()
        image, report = upscaler.upscale(Path(sys.argv[2]), target_label="2K", profile="Studio")
        save_output_image(image, Path(sys.argv[3]), icc_profile=report.icc_profile)
        return

    ui_main()


if __name__ == "__main__":
    main()
