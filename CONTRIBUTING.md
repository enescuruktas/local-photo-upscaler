# Contributing to Local Photo Upscaler

Thank you for your interest in contributing!

## Development Setup

1. Create a virtual environment with Python 3.11 or newer (3.12 recommended):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements-dev.txt
   ```

2. (Optional, for real GPU integration tests) Download the NCNN Vulkan binaries and models:

   ```powershell
   python scripts/setup_models.py
   ```

## Code Quality Checks

Run the linter and unit test suite before opening a pull request:

```powershell
ruff check .
pytest -m "not gpu"
```

If you have a Vulkan-capable GPU and local NCNN binaries installed, you can also run:

```powershell
pytest -m gpu
```

## Guidelines

- Keep all image processing 100% offline with zero telemetry or cloud calls.
- Add unit tests for new logic and bug fixes.
- Keep documentation (`README.md`, `README.tr.md`) accurate and aligned with actual behavior.
- Do not commit personal photos, `outputs/`, `tools/`, `models/`, or large binary files.
