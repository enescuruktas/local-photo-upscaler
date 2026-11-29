# Security Policy

## Local-Only & Privacy Guarantee

Local Photo Upscaler processes all images locally on your machine:

- No photographs, metadata, or usage telemetry are ever uploaded or transmitted.
- Network access is only used when you explicitly run `setup.bat` / `scripts/setup_models.py` to install Python packages and official NCNN Vulkan releases.
- Subprocesses are invoked with explicit argument lists (`shell=False`) and validated paths.
- Image loading enforces pixel limits (`MAX_IMAGE_PIXELS`) to protect against decompression bombs.

## Reporting a Vulnerability

If you discover a security issue (such as unsafe path handling, archive extraction bugs, or command injection), please do **not** open a public issue with exploit details. Instead, report it privately to the repository maintainer via GitHub Security Advisories or direct maintainer contact once the repository is published.
