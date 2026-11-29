"""Build a portable Windows one-folder distribution using PyInstaller."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "dist" / "LocalPhotoUpscaler"


def main() -> int:
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        "LocalPhotoUpscaler",
        "--hidden-import",
        "PIL._tkinter_finder",
        "--hidden-import",
        "scripts.setup_models",
        str(ROOT / "main.py"),
    ]
    print("Running:", " ".join(cmd))
    completed = subprocess.run(cmd, cwd=str(ROOT), check=False)
    if completed.returncode != 0:
        return completed.returncode

    # Copy documentation and model setup helper alongside the portable executable.
    for filename in ("README.md", "README.tr.md", "THIRD_PARTY_NOTICES.md"):
        src = ROOT / filename
        if src.is_file():
            shutil.copy2(src, DIST_DIR / filename)

    scripts_dest = DIST_DIR / "scripts"
    scripts_dest.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "scripts" / "setup_models.py", scripts_dest / "setup_models.py")

    (DIST_DIR / "setup_models.bat").write_text(
        '@echo off\r\ncd /d "%~dp0"\r\n"LocalPhotoUpscaler.exe" --setup-models\r\necho Models setup finished.\r\npause\r\n',
        encoding="utf-8",
    )

    print(f"Portable build ready at: {DIST_DIR}")
    print("Note: End users can run 'setup_models.bat' (no Python required) before launching LocalPhotoUpscaler.exe.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
