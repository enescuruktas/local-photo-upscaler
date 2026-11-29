"""Image sharpness, resolution, and scene analysis."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None


def compute_laplacian_sharpness(image: Image.Image) -> float:
    """Estimate image focus/sharpness using Laplacian variance (with NumPy fallback)."""
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    if cv2 is not None:
        return float(cv2.Laplacian(gray.astype(np.uint8), cv2.CV_64F).var())

    # Discrete 2D Laplacian kernel fallback when OpenCV is unavailable.
    padded = np.pad(gray, 1, mode="edge")
    lap = (
        padded[:-2, 1:-1]
        + padded[2:, 1:-1]
        + padded[1:-1, :-2]
        + padded[1:-1, 2:]
        - 4.0 * gray
    )
    return float(np.var(lap))


def analyze_image_quality(image: Image.Image) -> tuple[str, float]:
    """Recommend 2K or 4K target based on source megapixels and Laplacian sharpness."""
    sharpness = compute_laplacian_sharpness(image)
    width, height = image.size
    megapixels = (width * height) / 1_000_000.0
    if megapixels >= 2.4 and sharpness >= 120.0:
        return "4K", sharpness
    return "2K", sharpness


def detect_scene(image: Image.Image) -> str:
    """Classify the photo into one of: old_photo, low_light, overexposed, portrait, general."""
    arr = np.asarray(image.convert("RGB"), dtype=np.float32) / 255.0
    gray = np.asarray(image.convert("L"), dtype=np.float32) / 255.0
    brightness = float(gray.mean())
    contrast = float(gray.std())
    saturation = float((arr.max(axis=2) - arr.min(axis=2)).mean())

    old_photo_score = 0
    if saturation < 0.12:
        old_photo_score += 1
    if contrast < 0.16:
        old_photo_score += 1
    if looks_sepia(arr):
        old_photo_score += 1

    if old_photo_score >= 2:
        return "old_photo"
    if brightness < 0.33:
        return "low_light"
    if brightness > 0.72 and contrast < 0.22:
        return "overexposed"
    if detect_faces(image) > 0:
        return "portrait"
    return "general"


def looks_sepia(arr: np.ndarray) -> bool:
    """Return True if channel means exhibit a warm sepia cast."""
    r_mean = float(arr[:, :, 0].mean())
    g_mean = float(arr[:, :, 1].mean())
    b_mean = float(arr[:, :, 2].mean())
    return r_mean > g_mean > b_mean and (r_mean - b_mean) > 0.08


@lru_cache(maxsize=4)
def load_face_cascade(cascade_path: Path | None = None) -> object | None:
    """Load Haar cascade via UTF-8 Python I/O + OpenCV FileStorage so Unicode/space paths work on Windows."""
    if cv2 is None:
        return None
    target_path = cascade_path or (Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
    if not target_path.is_file():
        return None
    xml_text = target_path.read_text(encoding="utf-8")
    fs = cv2.FileStorage(xml_text, cv2.FILE_STORAGE_READ | cv2.FILE_STORAGE_MEMORY)
    try:
        classifier = cv2.CascadeClassifier()
        if classifier.read(fs.getFirstTopLevelNode()) and not classifier.empty():
            return classifier
        return None
    finally:
        fs.release()


def detect_faces(image: Image.Image, cascade_path: Path | None = None) -> int:
    """Detect frontal faces using OpenCV Haar cascades if available."""
    if cv2 is None:
        return 0
    try:
        classifier = load_face_cascade(cascade_path)
        if classifier is None:
            return 0
        gray = np.asarray(image.convert("L"))
        faces = classifier.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(48, 48),
        )
        return len(faces)
    except Exception:
        return 0


def resolve_profile(profile: str, scene: str) -> str:
    """Resolve 'Auto' profile into a concrete enhancement profile for the detected scene."""
    if profile != "Auto":
        return profile

    mapping = {
        "old_photo": "Old Photo",
        "low_light": "Natural",
        "overexposed": "Natural",
        "portrait": "Natural",
        "general": "Studio",
    }
    return mapping.get(scene, "Natural")


def calculate_target_size(source_size: tuple[int, int], target_long_edge: int) -> tuple[int, int]:
    """Compute target (width, height) preserving aspect ratio without upscaling past source if larger."""
    width, height = source_size
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid image dimensions: {source_size}")
    source_long_edge = max(width, height)
    if source_long_edge >= target_long_edge:
        return source_size

    scale = target_long_edge / source_long_edge
    return max(1, round(width * scale)), max(1, round(height * scale))
