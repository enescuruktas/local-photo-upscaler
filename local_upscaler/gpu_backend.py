"""NCNN Vulkan GPU backend discovery, command construction, and safe execution."""

from __future__ import annotations

import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .config import DEFAULT_SUBPROCESS_TIMEOUT_SEC


class UpscaleCancelledError(RuntimeError):
    """Raised when an upscaling operation is cancelled by the user."""


@dataclass(frozen=True)
class BackendPaths:
    """Resolved executable and model paths for NCNN Vulkan backends."""

    realesrgan_exe: Path
    realesrgan_models_dir: Path
    realsr_dir: Path
    realsr_exe: Path
    realsr_model_dir: Path


def discover_backend_paths(tool_dir: Path) -> BackendPaths:
    """Resolve expected NCNN Vulkan executable and model paths under tool_dir."""
    realesrgan_dir = tool_dir / "realesrgan"
    realsr_dir = tool_dir / "realsr" / "realsr-ncnn-vulkan-20220728-windows"
    return BackendPaths(
        realesrgan_exe=realesrgan_dir / "realesrgan-ncnn-vulkan.exe",
        realesrgan_models_dir=realesrgan_dir / "models",
        realsr_dir=realsr_dir,
        realsr_exe=realsr_dir / "realsr-ncnn-vulkan.exe",
        realsr_model_dir=realsr_dir / "models-DF2K_JPEG",
    )


def has_realesrgan(paths: BackendPaths) -> bool:
    """Return True if Real-ESRGAN executable and x4plus model files exist."""
    return (
        paths.realesrgan_exe.is_file()
        and (paths.realesrgan_models_dir / "realesrgan-x4plus.param").is_file()
        and (paths.realesrgan_models_dir / "realesrgan-x4plus.bin").is_file()
    )


def has_realsr(paths: BackendPaths) -> bool:
    """Return True if RealSR executable and DF2K_JPEG model files exist."""
    return (
        paths.realsr_exe.is_file()
        and (paths.realsr_model_dir / "x4.param").is_file()
        and (paths.realsr_model_dir / "x4.bin").is_file()
    )


def build_realesrgan_command(
    exe_path: Path,
    model_path: Path,
    input_path: Path,
    output_path: Path,
    tile_size: str = "Auto",
    gpu_id: str = "Auto",
) -> list[str]:
    """Construct safe argument list for realesrgan-ncnn-vulkan."""
    cmd = [
        str(exe_path),
        "-i",
        str(input_path),
        "-o",
        str(output_path),
        "-n",
        "realesrgan-x4plus",
        "-s",
        "4",
        "-f",
        "png",
        "-m",
        str(model_path),
    ]
    if tile_size != "Auto":
        cmd.extend(["-t", str(int(tile_size))])
    if gpu_id != "Auto":
        cmd.extend(["-g", str(int(gpu_id))])
    return cmd


def build_realsr_command(
    exe_path: Path,
    input_path: Path,
    output_path: Path,
    tile_size: str = "Auto",
    gpu_id: str = "Auto",
) -> list[str]:
    """Construct safe argument list for realsr-ncnn-vulkan."""
    cmd = [
        str(exe_path),
        "-i",
        str(input_path),
        "-o",
        str(output_path),
        "-m",
        "models-DF2K_JPEG",
        "-s",
        "4",
        "-f",
        "png",
    ]
    if tile_size != "Auto":
        cmd.extend(["-t", str(int(tile_size))])
    if gpu_id != "Auto":
        cmd.extend(["-g", str(int(gpu_id))])
    return cmd


def _terminate_process(proc: subprocess.Popen[str]) -> None:
    """Terminate a child process cleanly, escalating to kill if needed."""
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=3)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=2)
        except Exception:
            pass


def run_cancellable_process(
    command: list[str],
    cwd: Path | None = None,
    timeout_sec: int = DEFAULT_SUBPROCESS_TIMEOUT_SEC,
    cancel_event: threading.Event | None = None,
) -> tuple[int, str, str]:
    """Execute a subprocess with cancellation and timeout support."""
    if cancel_event is not None and cancel_event.is_set():
        raise UpscaleCancelledError("Upscaling cancelled before backend start.")

    proc = subprocess.Popen(
        command,
        cwd=str(cwd) if cwd is not None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    deadline = time.monotonic() + timeout_sec
    try:
        while proc.poll() is None:
            if cancel_event is not None and cancel_event.is_set():
                _terminate_process(proc)
                raise UpscaleCancelledError("Upscaling cancelled by user.")
            if time.monotonic() > deadline:
                _terminate_process(proc)
                raise TimeoutError(f"GPU backend timed out after {timeout_sec}s.")
            time.sleep(0.1)

        stdout, stderr = proc.communicate()
        return proc.returncode, stdout or "", stderr or ""
    except BaseException:
        _terminate_process(proc)
        raise


def _run_ncnn_image_command(
    command: list[str],
    temp_output: Path,
    target_size: tuple[int, int],
    cwd: Path | None,
    timeout_sec: int,
    cancel_event: threading.Event | None,
    notes: list[str],
    backend_label: str,
) -> Image.Image | None:
    """Run an NCNN command and return the resized RGB result, or None on failure."""
    try:
        returncode, _stdout, stderr = run_cancellable_process(
            command,
            cwd=cwd,
            timeout_sec=timeout_sec,
            cancel_event=cancel_event,
        )
    except UpscaleCancelledError:
        raise
    except TimeoutError as exc:
        notes.append(f"{backend_label}: {exc}")
        return None
    except OSError as exc:
        notes.append(f"{backend_label} failed to launch: {exc}")
        return None

    if returncode != 0 or not temp_output.exists():
        detail = stderr.strip().splitlines()[-1] if stderr.strip() else f"exit code {returncode}"
        notes.append(f"{backend_label} failed ({detail}).")
        return None

    with Image.open(temp_output) as out_img:
        result = out_img.convert("RGB")
        if result.size != target_size:
            result = result.resize(target_size, Image.Resampling.LANCZOS)
        return result


def run_realesrgan_ncnn(
    tool_dir: Path,
    image: Image.Image,
    target_size: tuple[int, int],
    notes: list[str],
    tile_size: str = "Auto",
    gpu_id: str = "Auto",
    timeout_sec: int = DEFAULT_SUBPROCESS_TIMEOUT_SEC,
    cancel_event: threading.Event | None = None,
) -> Image.Image | None:
    """Run Real-ESRGAN NCNN Vulkan with automatic low-VRAM tile retry on failure."""
    paths = discover_backend_paths(tool_dir)
    if not has_realesrgan(paths):
        notes.append(
            "Real-ESRGAN NCNN Vulkan executable or x4plus model files not found in tools/realesrgan."
        )
        return None

    with tempfile.TemporaryDirectory() as tmp_dir_name:
        tmp_dir = Path(tmp_dir_name)
        temp_input = tmp_dir / "input.png"
        temp_output = tmp_dir / "upscaled.png"
        image.save(temp_input, format="PNG")

        attempts = [tile_size]
        if tile_size == "Auto":
            attempts.append("128")

        for idx, current_tile in enumerate(attempts):
            if temp_output.exists():
                temp_output.unlink()
            cmd = build_realesrgan_command(
                exe_path=paths.realesrgan_exe,
                model_path=paths.realesrgan_models_dir,
                input_path=temp_input,
                output_path=temp_output,
                tile_size=current_tile,
                gpu_id=gpu_id,
            )
            result = _run_ncnn_image_command(
                command=cmd,
                temp_output=temp_output,
                target_size=target_size,
                cwd=None,
                timeout_sec=timeout_sec,
                cancel_event=cancel_event,
                notes=notes,
                backend_label="Real-ESRGAN NCNN Vulkan",
            )
            if result is not None:
                if idx > 0:
                    notes.append(f"Succeeded on low-VRAM retry with tile size {current_tile}.")
                notes.append("GPU backend verified: Real-ESRGAN NCNN Vulkan.")
                return result
    return None


def run_realsr_ncnn(
    tool_dir: Path,
    image: Image.Image,
    target_size: tuple[int, int],
    notes: list[str],
    profile: str,
    tile_size: str = "Auto",
    gpu_id: str = "Auto",
    timeout_sec: int = DEFAULT_SUBPROCESS_TIMEOUT_SEC,
    cancel_event: threading.Event | None = None,
) -> Image.Image | None:
    """Run RealSR NCNN Vulkan with automatic low-VRAM tile retry on failure."""
    paths = discover_backend_paths(tool_dir)
    if not has_realsr(paths):
        notes.append("RealSR NCNN Vulkan executable or models-DF2K_JPEG not found in tools/realsr.")
        return None

    with tempfile.TemporaryDirectory() as tmp_dir_name:
        tmp_dir = Path(tmp_dir_name)
        temp_input = tmp_dir / "input.png"
        temp_output = tmp_dir / "upscaled.png"
        image.save(temp_input, format="PNG")

        attempts = [tile_size]
        if tile_size == "Auto":
            attempts.append("128")

        for idx, current_tile in enumerate(attempts):
            if temp_output.exists():
                temp_output.unlink()
            cmd = build_realsr_command(
                exe_path=paths.realsr_exe,
                input_path=temp_input,
                output_path=temp_output,
                tile_size=current_tile,
                gpu_id=gpu_id,
            )
            result = _run_ncnn_image_command(
                command=cmd,
                temp_output=temp_output,
                target_size=target_size,
                cwd=paths.realsr_dir,
                timeout_sec=timeout_sec,
                cancel_event=cancel_event,
                notes=notes,
                backend_label="RealSR NCNN Vulkan",
            )
            if result is not None:
                if idx > 0:
                    notes.append(f"Succeeded on low-VRAM retry with tile size {current_tile}.")
                notes.append(f"GPU backend verified for {profile}: RealSR NCNN Vulkan.")
                return result
    return None
