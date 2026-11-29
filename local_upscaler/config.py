"""Centralized configuration and user preferences for Local Photo Upscaler."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

APP_NAME = "Local Photo Upscaler"
APP_VERSION = "1.0.0"


def get_app_root() -> Path:
    """Return the application root directory for both source runs and PyInstaller builds."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent

TARGET_LONG_EDGE: dict[str, int] = {
    "2K": 2560,
    "4K": 3840,
}

SUPPORTED_IMAGE_EXTENSIONS: tuple[str, ...] = (
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
)

# Guard against decompression bombs while still allowing large camera photos (~100 MP).
MAX_IMAGE_PIXELS = 100_000_000
DEFAULT_SUBPROCESS_TIMEOUT_SEC = 600
VALID_TILE_SIZES: tuple[str, ...] = ("Auto", "256", "128", "64")
VALID_GPU_IDS: tuple[str, ...] = ("Auto", "0", "1", "2")

CANONICAL_PROFILES: tuple[str, ...] = (
    "Auto",
    "Natural",
    "Studio",
    "Strong Restore",
    "Old Photo",
)

# Map both English and Turkish UI/CLI profile names to canonical internal names.
PROFILE_ALIASES: dict[str, str] = {
    "auto": "Auto",
    "otomatik": "Auto",
    "natural": "Natural",
    "dogal": "Natural",
    "doğal": "Natural",
    "studio": "Studio",
    "studyo": "Studio",
    "stüdyo": "Studio",
    "strong restore": "Strong Restore",
    "guclu restore": "Strong Restore",
    "güçlü restore": "Strong Restore",
    "old photo": "Old Photo",
    "eski fotograf": "Old Photo",
    "eski fotoğraf": "Old Photo",
}


def normalize_profile_name(profile: str) -> str:
    """Normalize English or Turkish profile names to canonical profile identifiers."""
    key = profile.strip().lower()
    if key in PROFILE_ALIASES:
        return PROFILE_ALIASES[key]
    raise ValueError(f"Unsupported profile: {profile}")


def get_settings_path() -> Path:
    """Return the per-user settings JSON path."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "LocalPhotoUpscaler" / "settings.json"
    return Path.home() / ".local_photo_upscaler" / "settings.json"


@dataclass
class AppSettings:
    """Persisted desktop UI preferences."""

    language: str = "en"
    output_dir: str = ""
    target: str = "2K"
    profile: str = "Auto"
    force_4k: bool = False
    tile_size: str = "Auto"
    gpu_id: str = "Auto"

    @classmethod
    def load(cls, path: Path | None = None) -> AppSettings:
        """Load settings from disk, falling back to defaults on any error."""
        target_path = path or get_settings_path()
        default_output = str(get_app_root() / "outputs")
        if not target_path.exists():
            return cls(output_dir=default_output)
        try:
            raw = json.loads(target_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return cls(output_dir=default_output)
            defaults = cls(output_dir=default_output)
            return cls(
                language=raw.get("language", defaults.language)
                if raw.get("language") in ("en", "tr")
                else defaults.language,
                output_dir=str(raw.get("output_dir") or defaults.output_dir),
                target=raw.get("target", defaults.target)
                if raw.get("target") in TARGET_LONG_EDGE
                else defaults.target,
                profile=raw.get("profile", defaults.profile)
                if raw.get("profile") in CANONICAL_PROFILES
                else defaults.profile,
                force_4k=bool(raw.get("force_4k", defaults.force_4k)),
                tile_size=raw.get("tile_size", defaults.tile_size)
                if raw.get("tile_size") in VALID_TILE_SIZES
                else defaults.tile_size,
                gpu_id=raw.get("gpu_id", defaults.gpu_id)
                if raw.get("gpu_id") in VALID_GPU_IDS
                else defaults.gpu_id,
            )
        except Exception:
            return cls(output_dir=str(Path.cwd() / "outputs"))

    def save(self, path: Path | None = None) -> None:
        """Persist settings to disk safely."""
        target_path = path or get_settings_path()
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(
            json.dumps(asdict(self), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
