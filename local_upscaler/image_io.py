"""Safe image loading, EXIF/alpha/ICC handling, and output file saving."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from .config import MAX_IMAGE_PIXELS, SUPPORTED_IMAGE_EXTENSIONS

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

_TURKISH_MAP = str.maketrans(
    {
        "ı": "i",
        "İ": "i",
        "ş": "s",
        "Ş": "s",
        "ğ": "g",
        "Ğ": "g",
        "ü": "u",
        "Ü": "u",
        "ö": "o",
        "Ö": "o",
        "ç": "c",
        "Ç": "c",
    }
)


@dataclass
class LoadedImage:
    """Normalized image payload with optional alpha channel and ICC profile."""

    rgb: Image.Image
    alpha: Image.Image | None
    icc_profile: bytes | None
    source_format: str


def validate_input_path(input_path: Path) -> Path:
    """Validate that an input image path exists, is a file, and has a supported extension."""
    resolved = Path(input_path)
    if not resolved.exists():
        raise FileNotFoundError(f"Input image not found: {resolved}")
    if not resolved.is_file():
        raise ValueError(f"Input path is not a file: {resolved}")
    if resolved.stat().st_size == 0:
        raise ValueError(f"Input image file is empty: {resolved}")
    if resolved.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        supported = ", ".join(SUPPORTED_IMAGE_EXTENSIONS)
        raise ValueError(
            f"Unsupported image format '{resolved.suffix}'. Supported formats: {supported}"
        )
    return resolved


def load_image_safely(input_path: Path) -> LoadedImage:
    """Load an image, apply EXIF orientation, and preserve alpha & ICC metadata."""
    validated = validate_input_path(input_path)
    try:
        with Image.open(validated) as raw:
            raw.load()
            source_format = (raw.format or validated.suffix.lstrip(".")).upper()
            icc_profile = raw.info.get("icc_profile")
            oriented = ImageOps.exif_transpose(raw)

            has_alpha = (
                oriented.mode in ("RGBA", "LA")
                or (oriented.mode == "P" and "transparency" in oriented.info)
            )
            if has_alpha:
                rgba = oriented.convert("RGBA")
                alpha = rgba.getchannel("A")
                rgb = rgba.convert("RGB")
            else:
                alpha = None
                rgb = oriented.convert("RGB")

            return LoadedImage(
                rgb=rgb,
                alpha=alpha,
                icc_profile=icc_profile,
                source_format=source_format,
            )
    except Image.DecompressionBombError as exc:
        raise ValueError(
            f"Image exceeds maximum allowed pixel limit ({MAX_IMAGE_PIXELS:,} pixels): {validated.name}"
        ) from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"Unable to read corrupted or invalid image '{validated.name}': {exc}") from exc


def slugify_filename_part(value: str) -> str:
    """Sanitize a string for safe cross-platform filename usage."""
    normalized = value.translate(_TURKISH_MAP).lower().replace(" ", "-")
    cleaned = re.sub(r"[^a-z0-9_-]+", "", normalized)
    return cleaned.strip("-_") or "image"


def build_unique_output_path(output_dir: Path, base_name: str, suffix: str) -> Path:
    """Build a non-colliding output file path inside output_dir."""
    safe_base = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", base_name).strip(" .") or "upscaled"
    safe_suffix = suffix if suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS else ".png"
    candidate = output_dir / f"{safe_base}{safe_suffix}"
    counter = 2
    while candidate.exists():
        candidate = output_dir / f"{safe_base}_{counter}{safe_suffix}"
        counter += 1
    return candidate


def save_output_image(
    image: Image.Image,
    output_path: Path,
    icc_profile: bytes | None = None,
) -> Path:
    """Save the final image with format-appropriate quality and color profile settings."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ext = output_path.suffix.lower()

    save_kwargs: dict[str, object] = {}
    if icc_profile:
        save_kwargs["icc_profile"] = icc_profile

    to_save = image
    if ext in (".jpg", ".jpeg"):
        if to_save.mode != "RGB":
            to_save = to_save.convert("RGB")
        save_kwargs["quality"] = 95
        save_kwargs["subsampling"] = 0
        save_kwargs["optimize"] = True
    elif ext == ".webp":
        save_kwargs["quality"] = 95
        save_kwargs["method"] = 4
    elif ext == ".png":
        save_kwargs["optimize"] = True
    elif ext == ".bmp":
        if to_save.mode == "RGBA":
            to_save = to_save.convert("RGB")
        save_kwargs.pop("icc_profile", None)

    to_save.save(output_path, **save_kwargs)
    return output_path
