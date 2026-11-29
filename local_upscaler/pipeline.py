"""Main local upscaling pipeline orchestrating validation, analysis, enhancement, and GPU inference."""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .analysis import (
    analyze_image_quality,
    calculate_target_size,
    detect_scene,
    resolve_profile,
)
from .config import (
    DEFAULT_SUBPROCESS_TIMEOUT_SEC,
    TARGET_LONG_EDGE,
    get_app_root,
    normalize_profile_name,
)
from .enhancement import finish_photo_naturally, prepare_photo_naturally
from .gpu_backend import (
    UpscaleCancelledError,
    run_realesrgan_ncnn,
    run_realsr_ncnn,
)
from .image_io import load_image_safely


@dataclass
class UpscaleReport:
    """Structured report describing what was analyzed, selected, and produced."""

    source_size: tuple[int, int]
    output_size: tuple[int, int]
    profile: str
    effective_profile: str
    scene: str
    requested_target: str
    applied_target: str
    recommended_target: str
    engine: str
    sharpness_score: float
    notes: list[str]
    icc_profile: bytes | None = None


class LocalUpscaler:
    """Offline, GPU-accelerated photo upscaler using NCNN Vulkan backends."""

    def __init__(self, model_dir: str | Path | None = None, tool_dir: str | Path | None = None) -> None:
        app_root = get_app_root()
        self.model_dir = Path(model_dir) if model_dir is not None else (app_root / "models")
        self.tool_dir = Path(tool_dir) if tool_dir is not None else (app_root / "tools")

    def analyze_image(self, image: Image.Image) -> tuple[str, float]:
        """Recommend 2K or 4K target and return Laplacian sharpness score."""
        return analyze_image_quality(image)

    def upscale(
        self,
        input_path: str | Path,
        target_label: str,
        force_4k: bool = False,
        profile: str = "Auto",
        tile_size: str = "Auto",
        gpu_id: str = "Auto",
        timeout_sec: int = DEFAULT_SUBPROCESS_TIMEOUT_SEC,
        cancel_event: threading.Event | None = None,
    ) -> tuple[Image.Image, UpscaleReport]:
        """Load, analyze, enhance, and upscale a photo to 2K or 4K."""
        if target_label not in TARGET_LONG_EDGE:
            raise ValueError(f"Unknown target '{target_label}'. Expected one of: {list(TARGET_LONG_EDGE)}")

        canonical_profile = normalize_profile_name(profile)
        loaded = load_image_safely(Path(input_path))
        source = loaded.rgb

        recommended_target, sharpness = analyze_image_quality(source)
        scene = detect_scene(source)
        effective_profile = resolve_profile(canonical_profile, scene)

        notes: list[str] = [
            f"Detected scene: {scene}",
            f"Effective profile: {effective_profile}",
        ]
        if loaded.alpha is not None:
            notes.append("Preserving alpha transparency channel.")

        requested_target = target_label
        applied_target = target_label
        already_at_target = max(source.size) >= TARGET_LONG_EDGE[requested_target]
        if (
            not already_at_target
            and target_label == "4K"
            and recommended_target != "4K"
            and not force_4k
        ):
            notes.append(
                "Source resolution/sharpness analysis recommended 2K instead of 4K for natural results."
            )
            applied_target = "2K"

        target_long_edge = TARGET_LONG_EDGE[applied_target]
        target_size = calculate_target_size(source.size, target_long_edge)
        prepared = prepare_photo_naturally(source, effective_profile, scene, notes)

        if max(source.size) >= target_long_edge:
            notes.append(
                "Source already meets or exceeds target resolution; skipped redundant 4x AI upscaling."
            )
            result = prepared
            engine = "Passthrough (already >= target)"
        else:
            forced_backend = (
                os.environ.get("LPU_GPU_BACKEND")
                or os.environ.get("CODEX_GPU_BACKEND")
                or "ncnn"
            ).strip().lower()

            result = None
            engine = ""
            if forced_backend in ("", "ncnn"):
                if effective_profile in ("Natural", "Old Photo"):
                    result = run_realsr_ncnn(
                        tool_dir=self.tool_dir,
                        image=prepared,
                        target_size=target_size,
                        notes=notes,
                        profile=effective_profile,
                        tile_size=tile_size,
                        gpu_id=gpu_id,
                        timeout_sec=timeout_sec,
                        cancel_event=cancel_event,
                    )
                    if result is not None:
                        engine = "RealSR NCNN Vulkan"

                if result is None:
                    result = run_realesrgan_ncnn(
                        tool_dir=self.tool_dir,
                        image=prepared,
                        target_size=target_size,
                        notes=notes,
                        tile_size=tile_size,
                        gpu_id=gpu_id,
                        timeout_sec=timeout_sec,
                        cancel_event=cancel_event,
                    )
                    if result is not None:
                        engine = "Real-ESRGAN NCNN Vulkan"

            if result is None:
                raise RuntimeError(
                    "NCNN Vulkan GPU backend is unavailable or failed to run. "
                    "Ensure Vulkan GPU drivers are installed and run 'setup.bat' "
                    "(or 'python scripts/setup_models.py') to install the NCNN binaries and models."
                )

        if cancel_event is not None and cancel_event.is_set():
            raise UpscaleCancelledError("Upscaling cancelled by user.")

        finished = finish_photo_naturally(result, effective_profile, scene, notes)

        if loaded.alpha is not None:
            upscaled_alpha = loaded.alpha.resize(finished.size, Image.Resampling.LANCZOS)
            finished = finished.convert("RGBA")
            finished.putalpha(upscaled_alpha)

        report = UpscaleReport(
            source_size=source.size,
            output_size=finished.size,
            profile=canonical_profile,
            effective_profile=effective_profile,
            scene=scene,
            requested_target=requested_target,
            applied_target=applied_target,
            recommended_target=recommended_target,
            engine=engine,
            sharpness_score=sharpness,
            notes=notes,
            icc_profile=loaded.icc_profile,
        )
        return finished, report
