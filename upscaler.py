"""Backward-compatible facade for LocalUpscaler."""

from __future__ import annotations

from local_upscaler.config import TARGET_LONG_EDGE
from local_upscaler.gpu_backend import UpscaleCancelledError
from local_upscaler.pipeline import LocalUpscaler, UpscaleReport

__all__ = [
    "LocalUpscaler",
    "TARGET_LONG_EDGE",
    "UpscaleCancelledError",
    "UpscaleReport",
]
