"""Unit tests for configuration persistence and localization completeness."""

from __future__ import annotations

from pathlib import Path

from local_upscaler.config import AppSettings
from local_upscaler.i18n import TRANSLATIONS, tr_text


def test_app_settings_roundtrip_and_corrupt_fallback(tmp_path: Path) -> None:
    cfg_path = tmp_path / "settings.json"
    settings = AppSettings(
        language="tr",
        output_dir=str(tmp_path / "out"),
        target="4K",
        profile="Studio",
        force_4k=True,
        tile_size="128",
        gpu_id="0",
    )
    settings.save(cfg_path)

    loaded = AppSettings.load(cfg_path)
    assert loaded == settings

    cfg_path.write_text("{broken json", encoding="utf-8")
    fallback = AppSettings.load(cfg_path)
    assert fallback.language == "en"
    assert fallback.target == "2K"


def test_i18n_keys_match_between_english_and_turkish() -> None:
    en_keys = set(TRANSLATIONS["en"].keys())
    tr_keys = set(TRANSLATIONS["tr"].keys())
    assert en_keys == tr_keys
    assert tr_text("status_ready", "en") == "Ready"
    assert tr_text("status_ready", "tr") == "Hazır"
