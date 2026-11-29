# Local Photo Upscaler

**Local Photo Upscaler** is a 100% offline, privacy-first Windows desktop application that upscales and naturally enhances low-resolution or compressed photos to **2K (2560 px)** or **4K (3840 px)** using local **NCNN Vulkan** GPU acceleration (**Real-ESRGAN** and **RealSR**).

> Turkish documentation is available in [README.tr.md](README.tr.md).

## Why This Project Exists

Many AI photo upscalers require cloud uploads, paid subscriptions, accounts, or heavy CUDA/PyTorch installations. Local Photo Upscaler runs completely on your own machine using portable Vulkan binaries that work across **AMD, NVIDIA, and Intel** GPUs—with zero telemetry, zero cloud APIs, and conservative post-processing that avoids artificial "plastic" or over-sharpened HDR looks.

## Key Features

- **100% Offline & Private:** Once dependencies and models are installed, all processing stays on your local machine.
- **NCNN Vulkan GPU Acceleration:** Uses `realesrgan-ncnn-vulkan` (`realesrgan-x4plus`) and `realsr-ncnn-vulkan` (`models-DF2K_JPEG`).
- **Automatic Scene & Quality Analysis:** Detects `portrait`, `low_light`, `overexposed`, `old_photo`, and `general` scenes, and uses Laplacian sharpness + megapixel analysis to recommend 2K vs. 4K.
- **Automatic 4K-to-2K Safety Fallback:** Prevents blurry/artifacted 4K results on very low-quality sources unless you enable **Force 4K**.
- **Natural Image Enhancement:** Subtle shadow/highlight balance, gentle denoising on low-light/old photos, and conservative micro-sharpening.
- **Image Fidelity Details:** Preserves EXIF orientation, ICC color profiles, and alpha transparency (RGBA PNG/WebP). Skips redundant 4x AI upscaling when the source already meets or exceeds the target resolution.
- **Desktop UX:** Single or batch (multi-file) selection, side-by-side Before/After preview, Cancel support, duplicate-run protection, VRAM tile-size (`Auto`, `256`, `128`, `64`) and GPU device selection, live Windows GPU/VRAM monitoring, and English / Turkish (`Türkçe`) UI switching.

## System & GPU Requirements

- **OS:** Windows 10 / 11 (64-bit)
- **Python:** 3.11 or newer (Python 3.12 recommended)
- **GPU:** Vulkan-compatible GPU (AMD, NVIDIA, or Intel) with up-to-date graphics drivers
- **Disk Space:** ~300 MB for Python dependencies, NCNN Vulkan executables, and model weights

## Installation (Clean Windows Setup)

1. Clone or download this repository.
2. Run the automated setup script (creates `.venv`, installs Python packages, and downloads official NCNN Vulkan releases into `tools/`):

   ```bat
   setup.bat
   ```

   Or run the steps manually in PowerShell:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python scripts/setup_models.py
   ```

> **Network Disclosure:** `setup.bat` / `scripts/setup_models.py` downloads `realesrgan-ncnn-vulkan` (`v0.2.5.0`) from `xinntao/Real-ESRGAN` and `realsr-ncnn-vulkan` (`20220728`) from `nihui/realsr-ncnn-vulkan` over HTTPS on GitHub. Upstream releases do not publish SHA-256 digests, so `scripts/setup_models.py` verifies HTTP `Content-Length`, exact upstream byte size, ZIP CRC-32 integrity, and safe extraction paths (size and CRC-32 detect corruption/incomplete transfers, but are not cryptographic authenticity guarantees). After setup completes, the application runs completely offline.

## Portable Windows Executable (PyInstaller)

You can build a portable one-folder Windows distribution (no Python/venv required for end users) using PyInstaller:

```powershell
pip install pyinstaller
python scripts/build_exe.py
```

This outputs `dist/LocalPhotoUpscaler/LocalPhotoUpscaler.exe` along with `setup_models.bat`. End users do **not** need Python installed: they can run `setup_models.bat` (or `LocalPhotoUpscaler.exe --setup-models`) once to download the NCNN Vulkan backends and models into `tools/`, then launch `LocalPhotoUpscaler.exe` offline.

## Quick Start

### Desktop Application

Double-click `run.bat` or run:

```powershell
.\.venv\Scripts\python.exe main.py
```

1. Click **Select File(s)** to choose one or more photos.
2. Choose **Target** (`2K` or `4K`) and **Profile** (`Auto`, `Natural`, `Studio`, `Strong Restore`, `Old Photo`).
3. Click **Upscale & Save**. Outputs are saved to `outputs/` with non-colliding filenames.

### CLI Quality Evaluation Pipeline

Upscale an image from the command line and generate a structured JSON quality report (including downscaled full-reference SSIM and no-reference heuristic indicators):

```powershell
.\.venv\Scripts\python.exe professional_pipeline.py path\to\photo.jpg --target 4K --profile Auto
```

### GPU Backend Verification

Verify NCNN Vulkan execution using a synthetic test image:

```powershell
.\.venv\Scripts\python.exe verify_gpu_backends.py
```

## Supported Formats

- **Input:** `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tif`, `.tiff`
- **Output:** Saved in the source extension with format-appropriate quality (`JPEG` quality 95 / 4:4:4 subsampling, lossless `PNG` with alpha preserved, `WebP` quality 95).

## Enhancement Profiles

| Profile | Best For | Behavior |
| --- | --- | --- |
| **Auto** | Most photos | Maps `old_photo` -> `Old Photo`, `general` -> `Studio`, and `portrait`/`low_light`/`overexposed` -> `Natural`. |
| **Natural** | Portraits, low light, everyday photos | Prefers `RealSR` (with `Real-ESRGAN` fallback), minimal tone/sharpening adjustments. |
| **Studio** | Crisp general scenes | Uses `Real-ESRGAN`, balanced contrast and micro-sharpening. |
| **Strong Restore** | Soft or heavily compressed photos | Uses `Real-ESRGAN` with stronger contrast and clarity recovery. |
| **Old Photo** | Faded, sepia, or noisy vintage scans | Prefers `RealSR` (`models-DF2K_JPEG`), applies gentle denoising and conservative sharpening. |

## Project Architecture

```text
project/
  main.py                     # Desktop UI entry point
  upscaler.py                 # Backward-compatible facade for LocalUpscaler
  professional_pipeline.py    # CLI upscaler + JSON quality report generator
  verify_gpu_backends.py      # Synthetic GPU verification script
  local_upscaler/
    config.py                 # Constants, profile normalization, persisted AppSettings
    i18n.py                   # English (default) and Turkish UI translations
    image_io.py               # Safe loading, EXIF, alpha, ICC, format-aware saving
    analysis.py               # Laplacian sharpness, scene detection, target sizing
    enhancement.py            # Pre/post-processing tone and micro-sharpening
    gpu_backend.py            # NCNN Vulkan discovery, Popen cancellation, low-VRAM retry
    gpu_monitor.py            # Resilient Windows GPU/VRAM counter polling
    pipeline.py               # LocalUpscaler orchestration
    quality_eval.py           # Full-reference (downscaled SSIM) & heuristic metrics
    ui.py                     # Tkinter desktop application
  scripts/
    setup_models.py           # Official NCNN Vulkan & model downloader (Zip-Slip safe)
  tests/                      # Automated pytest suite
```

## Development & Testing

Install development dependencies (`pytest` and `ruff`):

```powershell
pip install -r requirements-dev.txt
ruff check .
pytest -m "not gpu"
```

Run GPU integration tests (requires local `tools/` binaries and a Vulkan GPU):

```powershell
pytest -m gpu
```

## Known Limitations

- **Vulkan GPU Required:** CPU-only execution is intentionally not enabled for Real-ESRGAN because CPU inference at 4x is impractically slow and unreliable on standard desktops.
- **Windows GPU Monitoring:** Live GPU utilization and VRAM counters rely on Windows Performance Counters (`Get-Counter`). If counters are unavailable or localized on a system, upscaling still succeeds normally.
- **Model Binaries Not Bundled in Git:** NCNN executables and model weights (~170 MB) are downloaded via `setup.bat` / `scripts/setup_models.py` rather than committed to the repository.

## Troubleshooting

- **"NCNN Vulkan GPU backend is unavailable or failed to run":** Run `setup.bat` (or `python scripts/setup_models.py`) and ensure your GPU driver supports Vulkan.
- **Out-of-memory / crash on large photos:** Lower **VRAM tile size** in the UI from `Auto` to `128` or `64`.

## License & Third-Party Acknowledgments

Original source code in this repository is licensed under the [MIT License](LICENSE).

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for licenses and attributions of Real-ESRGAN, RealSR, Tencent ncnn, and Python dependencies.
