"""Unit tests for GPU backend discovery, command construction, cancellation, and retries."""

from __future__ import annotations

import threading
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from local_upscaler.gpu_backend import (
    UpscaleCancelledError,
    build_realesrgan_command,
    build_realsr_command,
    discover_backend_paths,
    has_realesrgan,
    has_realsr,
    run_cancellable_process,
    run_realesrgan_ncnn,
)


def test_backend_discovery_and_command_construction(tmp_path: Path) -> None:
    paths = discover_backend_paths(tmp_path)
    assert not has_realesrgan(paths)
    assert not has_realsr(paths)

    paths.realesrgan_exe.parent.mkdir(parents=True)
    paths.realesrgan_exe.write_bytes(b"exe")
    paths.realesrgan_models_dir.mkdir(parents=True)
    (paths.realesrgan_models_dir / "realesrgan-x4plus.param").write_bytes(b"p")
    (paths.realesrgan_models_dir / "realesrgan-x4plus.bin").write_bytes(b"b")
    assert has_realesrgan(paths)

    cmd = build_realesrgan_command(
        exe_path=paths.realesrgan_exe,
        model_path=paths.realesrgan_models_dir,
        input_path=tmp_path / "in.png",
        output_path=tmp_path / "out.png",
        tile_size="128",
        gpu_id="0",
    )
    assert "-t" in cmd and "128" in cmd
    assert "-g" in cmd and "0" in cmd
    assert "-n" in cmd and "realesrgan-x4plus" in cmd

    realsr_cmd = build_realsr_command(
        exe_path=paths.realsr_exe,
        input_path=tmp_path / "in.png",
        output_path=tmp_path / "out.png",
        tile_size="Auto",
        gpu_id="Auto",
    )
    assert "-t" not in realsr_cmd
    assert "-g" not in realsr_cmd
    assert "models-DF2K_JPEG" in realsr_cmd


def test_run_cancellable_process_raises_when_cancelled_before_start() -> None:
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(UpscaleCancelledError):
        run_cancellable_process(["python", "--version"], cancel_event=cancel)


def test_run_realesrgan_retries_with_smaller_tile_on_auto_failure(tmp_path: Path) -> None:
    paths = discover_backend_paths(tmp_path)
    paths.realesrgan_exe.parent.mkdir(parents=True)
    paths.realesrgan_exe.write_bytes(b"exe")
    paths.realesrgan_models_dir.mkdir(parents=True)
    (paths.realesrgan_models_dir / "realesrgan-x4plus.param").write_bytes(b"p")
    (paths.realesrgan_models_dir / "realesrgan-x4plus.bin").write_bytes(b"b")

    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **_kwargs: object) -> tuple[int, str, str]:
        calls.append(cmd)
        if "-t" not in cmd:
            return 1, "", "vkAllocateMemory failed"
        out_path = Path(cmd[cmd.index("-o") + 1])
        Image.new("RGB", (64, 64), color=(120, 120, 120)).save(out_path, format="PNG")
        return 0, "", ""

    notes: list[str] = []
    source = Image.new("RGB", (16, 16), color=(100, 100, 100))
    with patch("local_upscaler.gpu_backend.run_cancellable_process", side_effect=fake_run):
        result = run_realesrgan_ncnn(
            tool_dir=tmp_path,
            image=source,
            target_size=(64, 64),
            notes=notes,
            tile_size="Auto",
        )

    assert result is not None
    assert result.size == (64, 64)
    assert len(calls) == 2
    assert "-t" in calls[1] and "128" in calls[1]
    assert any("low-VRAM retry" in n for n in notes)
