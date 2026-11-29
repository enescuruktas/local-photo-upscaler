"""Quality evaluation metrics distinguishing full-reference fidelity from no-reference heuristics."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image
from skimage.filters import sobel
from skimage.measure import shannon_entropy
from skimage.metrics import structural_similarity

from .analysis import compute_laplacian_sharpness
from .image_io import load_image_safely

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None


def _estimate_noise(gray_norm: np.ndarray) -> float:
    """Estimate high-frequency noise residual relative to a Gaussian-smoothed baseline."""
    if cv2 is not None:
        smooth = cv2.GaussianBlur(gray_norm, (0, 0), 1.2)
    else:
        # Simple 3x3 box blur fallback when OpenCV is unavailable.
        padded = np.pad(gray_norm, 1, mode="edge")
        smooth = (
            padded[:-2, :-2]
            + padded[:-2, 1:-1]
            + padded[:-2, 2:]
            + padded[1:-1, :-2]
            + padded[1:-1, 1:-1]
            + padded[1:-1, 2:]
            + padded[2:, :-2]
            + padded[2:, 1:-1]
            + padded[2:, 2:]
        ) / 9.0
    return float(np.std(gray_norm - smooth))


def analyze_image_metrics(path: Path) -> dict[str, float | int | str]:
    """Compute no-reference heuristic image indicators for a single image file."""
    loaded = load_image_safely(path)
    image = loaded.rgb
    gray_u8 = np.asarray(image.convert("L"), dtype=np.uint8)
    gray_norm = gray_u8.astype(np.float32) / 255.0

    sharpness = compute_laplacian_sharpness(image)
    edge_energy = float(np.mean(np.abs(sobel(gray_norm))))
    noise_estimate = _estimate_noise(gray_norm)

    file_size = path.stat().st_size
    width, height = image.size
    return {
        "path": str(path),
        "format": loaded.source_format,
        "width": width,
        "height": height,
        "megapixels": round((width * height) / 1_000_000.0, 3),
        "file_size_bytes": file_size,
        "file_size_kb": round(file_size / 1024.0, 2),
        "bits_per_pixel": round((file_size * 8) / max(1, width * height), 4),
        "brightness_mean": round(float(gray_norm.mean()), 4),
        "brightness_std": round(float(gray_norm.std()), 4),
        "black_clip_ratio": round(float((gray_norm < 0.02).mean()), 4),
        "white_clip_ratio": round(float((gray_norm > 0.98).mean()), 4),
        "laplacian_sharpness_heuristic": round(sharpness, 3),
        "edge_energy_heuristic": round(edge_energy, 5),
        "noise_estimate_heuristic": round(noise_estimate, 5),
        "entropy": round(float(shannon_entropy(gray_u8)), 4),
    }


def compare_upscaled_image(input_path: Path, output_path: Path) -> dict[str, object]:
    """Compare an upscaled output against its source by downscaling output back to source dimensions."""
    input_img = load_image_safely(input_path).rgb
    output_img = load_image_safely(output_path).rgb
    output_down = output_img.resize(input_img.size, Image.Resampling.LANCZOS)

    in_gray = np.asarray(input_img.convert("L"), dtype=np.float32) / 255.0
    out_gray = np.asarray(output_down.convert("L"), dtype=np.float32) / 255.0

    ssim_downscaled = float(structural_similarity(in_gray, out_gray, data_range=1.0))
    in_edges = float(np.mean(np.abs(sobel(in_gray))))
    out_edges = float(np.mean(np.abs(sobel(out_gray))))
    edge_gain = out_edges / max(in_edges, 1e-6)

    in_noise = _estimate_noise(in_gray)
    out_noise = _estimate_noise(out_gray)
    noise_ratio = out_noise / max(in_noise, 1e-6)

    in_size = input_path.stat().st_size
    out_size = output_path.stat().st_size
    size_ratio = out_size / max(in_size, 1)

    notes: list[str] = []
    if ssim_downscaled >= 0.94:
        notes.append("High structural fidelity preserved relative to source (downscaled SSIM >= 0.94).")
    elif ssim_downscaled >= 0.85:
        notes.append("Moderate structural fidelity; tone/contrast adjustments shifted pixel values slightly.")
    else:
        notes.append("Low downscaled SSIM; inspect output visually for over-processing or artifacts.")

    if edge_gain > 1.02:
        notes.append("Downscaled edge energy increased slightly, indicating preserved/crisp edge contrast.")
    else:
        notes.append("Downscaled edge energy remained conservative.")

    if noise_ratio > 1.20:
        notes.append("Estimated high-frequency residual increased noticeably; sharpening may be aggressive.")
    elif noise_ratio < 0.85:
        notes.append("Estimated high-frequency noise was reduced.")
    else:
        notes.append("Noise level remained close to source.")

    return {
        "full_reference_metrics": {
            "ssim_downscaled": round(ssim_downscaled, 4),
        },
        "heuristic_indicators": {
            "downscaled_edge_gain_ratio": round(edge_gain, 4),
            "downscaled_noise_ratio": round(noise_ratio, 4),
            "file_size_ratio": round(size_ratio, 4),
        },
        "notes": notes,
    }
