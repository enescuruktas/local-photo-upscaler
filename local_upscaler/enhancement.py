"""Conservative pre-processing and post-processing photo enhancement."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

_PRE_STRENGTH: dict[str, dict[str, float]] = {
    "Natural": {
        "autocontrast": 0.10,
        "shadow_lift": 1.008,
        "highlight_hold": 0.997,
        "color": 1.0,
        "contrast": 1.003,
    },
    "Studio": {
        "autocontrast": 0.30,
        "shadow_lift": 1.02,
        "highlight_hold": 0.992,
        "color": 1.008,
        "contrast": 1.01,
    },
    "Strong Restore": {
        "autocontrast": 0.55,
        "shadow_lift": 1.035,
        "highlight_hold": 0.988,
        "color": 1.012,
        "contrast": 1.016,
    },
    "Old Photo": {
        "autocontrast": 0.22,
        "shadow_lift": 1.015,
        "highlight_hold": 0.994,
        "color": 0.998,
        "contrast": 1.006,
    },
}

_POST_STRENGTH: dict[str, dict[str, float]] = {
    "Natural": {"radius": 0.35, "percent": 10, "contrast": 1.0, "sharpness": 1.0},
    "Studio": {"radius": 0.55, "percent": 24, "contrast": 1.003, "sharpness": 1.004},
    "Strong Restore": {"radius": 0.75, "percent": 36, "contrast": 1.006, "sharpness": 1.008},
    "Old Photo": {"radius": 0.28, "percent": 8, "contrast": 1.0, "sharpness": 1.0},
}


def prepare_photo_naturally(
    image: Image.Image,
    profile: str,
    scene: str,
    notes: list[str],
) -> Image.Image:
    """Apply subtle tone, shadow/highlight balance, and gentle denoising before AI upscaling."""
    cfg = _PRE_STRENGTH.get(profile, _PRE_STRENGTH["Natural"]).copy()

    if scene == "low_light":
        cfg["shadow_lift"] += 0.012
        cfg["contrast"] += 0.004
    elif scene == "overexposed":
        cfg["highlight_hold"] -= 0.004
    elif scene == "portrait":
        cfg["contrast"] -= 0.002
    elif scene == "old_photo":
        cfg["color"] = min(cfg["color"], 1.0)

    img = ImageOps.autocontrast(image, cutoff=cfg["autocontrast"], preserve_tone=True)
    arr = np.asarray(img, dtype=np.float32) / 255.0
    luminance = arr.mean(axis=2, keepdims=True)
    shadow_mask = np.clip(1.0 - luminance * 1.35, 0.0, 1.0)
    highlight_mask = np.clip((luminance - 0.70) / 0.30, 0.0, 1.0)
    arr = arr * (1.0 + shadow_mask * (cfg["shadow_lift"] - 1.0))
    arr = arr * (1.0 - highlight_mask * (1.0 - cfg["highlight_hold"]))
    arr = np.clip(arr, 0.0, 1.0)

    if scene in ("low_light", "old_photo") and cv2 is not None:
        denoise_bgr = cv2.cvtColor((arr * 255.0).astype(np.uint8), cv2.COLOR_RGB2BGR)
        denoised = cv2.fastNlMeansDenoisingColored(denoise_bgr, None, 2, 2, 5, 11)
        arr = cv2.cvtColor(denoised, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0

    img = Image.fromarray((arr * 255.0).astype(np.uint8))
    img = ImageEnhance.Color(img).enhance(cfg["color"])
    img = ImageEnhance.Contrast(img).enhance(cfg["contrast"])
    notes.append(f"Applied scene-adapted tone and light balance ({profile} profile).")
    return img


def finish_photo_naturally(
    image: Image.Image,
    profile: str,
    scene: str,
    notes: list[str],
) -> Image.Image:
    """Apply conservative micro-sharpening after upscaling without plastic artifacts."""
    cfg = _POST_STRENGTH.get(profile, _POST_STRENGTH["Natural"]).copy()

    if scene == "portrait":
        cfg["percent"] = max(6, int(cfg["percent"]) - 8)
        cfg["sharpness"] = min(cfg["sharpness"], 1.002)
    elif scene == "old_photo":
        cfg["percent"] = max(6, int(cfg["percent"]) - 4)
    elif scene == "low_light":
        cfg["contrast"] += 0.002

    img = image.filter(
        ImageFilter.UnsharpMask(
            radius=float(cfg["radius"]),
            percent=int(cfg["percent"]),
            threshold=4,
        )
    )
    img = ImageEnhance.Sharpness(img).enhance(cfg["sharpness"])
    img = ImageEnhance.Contrast(img).enhance(cfg["contrast"])
    notes.append(f"Applied gentle micro-sharpening ({profile} profile).")
    return img
