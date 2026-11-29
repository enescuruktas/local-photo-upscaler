# Third-Party Notices

Local Photo Upscaler integrates or depends on the following third-party open-source projects. Pretrained binaries and model weights are **not** bundled in this repository and are downloaded separately from their official upstream releases during setup (`scripts/setup_models.py`).

> **Integrity Verification Note:** The upstream GitHub releases for `realesrgan-ncnn-vulkan` (`v0.2.5.0`) and `realsr-ncnn-vulkan` (`20220728`) do not publish official SHA-256 digests. `scripts/setup_models.py` therefore validates HTTPS transport, HTTP `Content-Length`, exact upstream release byte size (`45,474,481` bytes and `64,005,701` bytes), ZIP CRC-32 integrity (`ZipFile.testzip()`), and safe extraction paths. Note that size and CRC-32 validation detect corruption and incomplete transfers, but are **not** cryptographic authenticity guarantees.

## External GPU Backends and Model Weights

1. **Real-ESRGAN & `realesrgan-ncnn-vulkan`**
   - Upstream: https://github.com/xinntao/Real-ESRGAN (Pinned release: `v0.2.5.0`)
   - License: **BSD 3-Clause License** (Copyright (c) 2021, Xintao Wang)
   - Notes: Both the source repository and release binaries/weights (`realesrgan-x4plus`) are distributed under the upstream BSD 3-Clause terms.

2. **RealSR & `realsr-ncnn-vulkan`**
   - Vulkan Wrapper Upstream: https://github.com/nihui/realsr-ncnn-vulkan (Pinned release: `20220728`) — **MIT License** (Copyright (c) 2019 nihui)
   - Research & Model Upstream: https://github.com/jixiaozhong/RealSR — **Apache License 2.0**
   - Notes: `models-DF2K_JPEG` weights originate from the RealSR project.

3. **Tencent `ncnn`**
   - Upstream: https://github.com/Tencent/ncnn
   - License: **BSD 3-Clause License** (Copyright (C) 2017 Tencent)

4. **Microsoft Visual C++ OpenMP Runtime (`vcomp140.dll`)**
   - Included in upstream NCNN Windows release archives. `vcomp140d.dll` (debug runtime, non-redistributable) is automatically deleted by `scripts/setup_models.py` if present.

## Python Dependencies

- **Pillow**: HPND License (Historical Permission Notice and Disclaimer)
- **NumPy**: BSD 3-Clause License
- **OpenCV (`opencv-contrib-python`)**: Apache License 2.0
- **scikit-image**: BSD 3-Clause License
- **pytest** (dev): MIT License
- **ruff** (dev): MIT License
- **pyinstaller** (optional packaging): GPL-2.0-or-later with Bootloader Exception (allows distributing standalone executables without GPL-licensing your application code)
