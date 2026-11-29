"""CLI pipeline to upscale a photo and generate a structured quality evaluation report."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from local_upscaler.image_io import (
    build_unique_output_path,
    save_output_image,
    slugify_filename_part,
)
from local_upscaler.pipeline import LocalUpscaler
from local_upscaler.quality_eval import analyze_image_metrics, compare_upscaled_image


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parse CLI arguments for the quality evaluation pipeline."""
    parser = argparse.ArgumentParser(
        description="Upscale an input photo locally and write a JSON quality evaluation report.",
    )
    parser.add_argument("input_path", type=Path, help="Path to the source image.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs"),
        help="Directory where upscaled image and JSON report are saved (default: outputs).",
    )
    parser.add_argument(
        "--target",
        choices=["2K", "4K"],
        default="4K",
        help="Target resolution label (default: 4K).",
    )
    parser.add_argument(
        "--profile",
        default="Auto",
        help="Enhancement profile: Auto, Natural, Studio, Strong Restore, Old Photo (default: Auto).",
    )
    parser.add_argument(
        "--force-4k",
        action="store_true",
        help="Force 4K target even if source quality analysis recommends 2K.",
    )
    parser.add_argument(
        "--tile-size",
        choices=["Auto", "256", "128", "64"],
        default="Auto",
        help="NCNN Vulkan tile size for VRAM control (default: Auto).",
    )
    parser.add_argument(
        "--gpu-id",
        choices=["Auto", "0", "1", "2"],
        default="Auto",
        help="Vulkan GPU device index (default: Auto).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run upscaling and emit a JSON quality report."""
    args = parse_args(sys.argv[1:] if argv is None else argv)
    input_path: Path = args.input_path.resolve()
    output_dir: Path = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    upscaler = LocalUpscaler()
    image, report = upscaler.upscale(
        input_path=input_path,
        target_label=args.target,
        force_4k=args.force_4k,
        profile=args.profile,
        tile_size=args.tile_size,
        gpu_id=args.gpu_id,
    )

    profile_slug = slugify_filename_part(report.effective_profile)
    scene_slug = slugify_filename_part(report.scene)
    target_slug = report.applied_target.lower()
    base_name = f"{input_path.stem}_{profile_slug}_{scene_slug}_{target_slug}"
    output_path = build_unique_output_path(output_dir, base_name, input_path.suffix)
    save_output_image(image, output_path, icc_profile=report.icc_profile)

    report_path = output_dir / f"{output_path.stem}_quality_report.json"
    payload = {
        "input_metrics": analyze_image_metrics(input_path),
        "output_metrics": analyze_image_metrics(output_path),
        "pipeline": {
            "selected_profile": report.profile,
            "effective_profile": report.effective_profile,
            "scene": report.scene,
            "engine": report.engine,
            "requested_target": report.requested_target,
            "applied_target": report.applied_target,
            "recommended_target": report.recommended_target,
            "notes": report.notes,
        },
        "comparison": compare_upscaled_image(input_path, output_path),
    }
    report_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(output_path), "report": str(report_path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
