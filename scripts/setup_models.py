"""Download and verify official NCNN Vulkan binaries and pretrained models into tools/."""

from __future__ import annotations

import argparse
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TOOLS_DIR = ROOT / "tools"

# Pinned upstream release URLs and verified asset byte sizes from GitHub Releases API.
# Upstream releases do not publish SHA-256 digests; we validate Content-Length,
# exact byte size, and ZIP CRC-32 integrity via ZipFile.testzip().
REALESRGAN_URL = (
    "https://github.com/xinntao/Real-ESRGAN/releases/download/"
    "v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip"
)
REALESRGAN_SIZE = 45474481

REALSR_URL = (
    "https://github.com/nihui/realsr-ncnn-vulkan/releases/download/"
    "20220728/realsr-ncnn-vulkan-20220728-windows.zip"
)
REALSR_SIZE = 64005701


def safe_extract_zip(archive_path: Path, target_dir: Path) -> None:
    """Verify ZIP CRC integrity and extract while preventing Zip Slip path traversal."""
    target_resolved = target_dir.resolve()
    target_resolved.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive_path, "r") as zf:
        bad_member = zf.testzip()
        if bad_member is not None:
            raise RuntimeError(f"Corrupted ZIP archive member detected: {bad_member}")
        for member in zf.infolist():
            dest = (target_resolved / member.filename).resolve()
            if not str(dest).startswith(str(target_resolved)):
                raise RuntimeError(f"Unsafe path in archive: {member.filename}")
        zf.extractall(target_resolved)


def _download_file(url: str, dest: Path, expected_size: int | None = None) -> None:
    print(f"Downloading: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "LocalPhotoUpscaler-Setup/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        header_len = resp.headers.get("Content-Length")
        if expected_size is not None and header_len is not None and int(header_len) != expected_size:
            raise RuntimeError(
                f"Unexpected Content-Length for {url}: got {header_len}, expected {expected_size}"
            )
        with dest.open("wb") as out:
            shutil.copyfileobj(resp, out)

    actual_size = dest.stat().st_size
    if actual_size == 0:
        raise RuntimeError(f"Downloaded file is empty: {url}")
    if expected_size is not None and actual_size != expected_size:
        raise RuntimeError(
            f"Incomplete or corrupted download from {url}: got {actual_size} bytes, expected {expected_size}"
        )


def setup_realesrgan(tools_dir: Path, force: bool = False) -> None:
    """Install Real-ESRGAN NCNN Vulkan into tools/realesrgan."""
    target = tools_dir / "realesrgan"
    exe = target / "realesrgan-ncnn-vulkan.exe"
    param = target / "models" / "realesrgan-x4plus.param"
    bin_file = target / "models" / "realesrgan-x4plus.bin"

    if not force and exe.is_file() and param.is_file() and bin_file.is_file():
        print("Real-ESRGAN NCNN Vulkan already installed. Skipping.")
        return

    with tempfile.TemporaryDirectory() as tmp_name:
        zip_path = Path(tmp_name) / "realesrgan.zip"
        _download_file(REALESRGAN_URL, zip_path, expected_size=REALESRGAN_SIZE)
        target.mkdir(parents=True, exist_ok=True)
        safe_extract_zip(zip_path, target)

    # Remove non-redistributable debug runtime DLL if present in upstream archive.
    debug_dll = target / "vcomp140d.dll"
    if debug_dll.exists():
        debug_dll.unlink()

    if not (exe.is_file() and param.is_file() and bin_file.is_file()):
        raise RuntimeError("Real-ESRGAN installation verification failed: expected files missing.")
    print("Real-ESRGAN NCNN Vulkan installed successfully.")


def setup_realsr(tools_dir: Path, force: bool = False) -> None:
    """Install RealSR NCNN Vulkan into tools/realsr."""
    target = tools_dir / "realsr"
    nested = target / "realsr-ncnn-vulkan-20220728-windows"
    exe = nested / "realsr-ncnn-vulkan.exe"
    param = nested / "models-DF2K_JPEG" / "x4.param"
    bin_file = nested / "models-DF2K_JPEG" / "x4.bin"

    if not force and exe.is_file() and param.is_file() and bin_file.is_file():
        print("RealSR NCNN Vulkan already installed. Skipping.")
        return

    with tempfile.TemporaryDirectory() as tmp_name:
        zip_path = Path(tmp_name) / "realsr.zip"
        _download_file(REALSR_URL, zip_path, expected_size=REALSR_SIZE)
        target.mkdir(parents=True, exist_ok=True)
        safe_extract_zip(zip_path, target)

    if not (exe.is_file() and param.is_file() and bin_file.is_file()):
        raise RuntimeError("RealSR installation verification failed: expected files missing.")
    print("RealSR NCNN Vulkan installed successfully.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install NCNN Vulkan binaries and models.")
    parser.add_argument("--force", action="store_true", help="Re-download and overwrite existing tools.")
    parser.add_argument(
        "--tools-dir",
        type=Path,
        default=DEFAULT_TOOLS_DIR,
        help="Target directory for NCNN Vulkan tools (default: <project>/tools).",
    )
    args = parser.parse_args(argv)

    tools_dir = args.tools_dir.resolve()
    tools_dir.mkdir(parents=True, exist_ok=True)
    setup_realesrgan(tools_dir, force=args.force)
    setup_realsr(tools_dir, force=args.force)
    print("All NCNN Vulkan backends and models are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
