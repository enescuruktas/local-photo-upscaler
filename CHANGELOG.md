# Changelog

All notable changes to this project will be documented in this file.

## [1.0.0] - 2026-11-29 (Initial Public Release)

### Added
- Modular `local_upscaler` package separating UI, configuration, i18n, image I/O, scene analysis, enhancement, GPU backend, GPU monitoring, and quality evaluation.
- English default UI with live switching to Turkish (`English` / `Türkçe`).
- Batch (multi-file) upscaling support, Cancel button, progress bar, duplicate-run protection, and "Open Output Folder" button.
- User preference persistence (`settings.json` in `%APPDATA%/LocalPhotoUpscaler`).
- Configurable VRAM tile size (`Auto`, `256`, `128`, `64`) and GPU device ID (`Auto`, `0`, `1`, `2`), with automatic low-VRAM retry (`-t 128`) when `Auto` fails.
- Reproducible setup scripts (`setup.bat` and `scripts/setup_models.py`) with Zip Slip protection.
- Automated `pytest` unit test suite, `ruff` configuration, and GitHub Actions CI workflow.
- `THIRD_PARTY_NOTICES.md`, `CONTRIBUTING.md`, `SECURITY.md`, `README.md`, and `README.tr.md`.

### Fixed
- EXIF orientation handling (`ImageOps.exif_transpose`) for rotated smartphone portraits.
- Alpha transparency preservation for RGBA/LA/palette-transparent PNG and WebP images.
- ICC color profile preservation during output saving.
- Format-aware output saving (`JPEG` subsampling=0 / quality=95, `PNG`, `WEBP`, `BMP`).
- Proper Laplacian variance sharpness estimation replacing global pixel variance.
- Redundant 4x AI upscaling skipped when source resolution already meets or exceeds target resolution.
- Turkish character slugification bug (mojibake) in output filenames.
- Hardcoded personal test paths removed from `verify_gpu_backends.py`.
- `scikit-image` added to `requirements.txt`.
