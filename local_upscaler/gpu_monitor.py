"""Resilient Windows GPU engine and VRAM utilization monitor."""

from __future__ import annotations

import subprocess
import threading
from collections.abc import Callable

_PS_COUNTER_SCRIPT = r"""
$engine = (Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction Stop).CounterSamples |
  Where-Object { $_.Path -match 'engtype_3D|engtype_Compute' } |
  Measure-Object -Property CookedValue -Sum
$mem = (Get-Counter '\GPU Process Memory(*)\Dedicated Usage' -ErrorAction Stop).CounterSamples |
  Measure-Object -Property CookedValue -Sum
Write-Output ($engine.Sum.ToString([System.Globalization.CultureInfo]::InvariantCulture) + ',' + (($mem.Sum / 1MB).ToString([System.Globalization.CultureInfo]::InvariantCulture)))
"""


def read_windows_gpu_metrics() -> tuple[float, float] | None:
    """Query Windows GPU engine utilization (%) and dedicated VRAM (MB). Returns None on failure."""
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_COUNTER_SCRIPT],
            capture_output=True,
            text=True,
            timeout=6,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return None

    if result.returncode != 0 or not result.stdout.strip():
        return None

    try:
        util_text, mem_text = result.stdout.strip().split(",", 1)
        return float(util_text), float(mem_text)
    except ValueError:
        return None


class GpuMonitor:
    """Background poller for GPU activity that never interrupts image processing."""

    def __init__(
        self,
        on_sample: Callable[[float, float, bool], None],
        poll_interval_sec: float = 1.5,
    ) -> None:
        self._on_sample = on_sample
        self._poll_interval_sec = poll_interval_sec
        self._stop_event: threading.Event | None = None
        self._thread: threading.Thread | None = None
        self.seen_active = False

    def start(self) -> None:
        """Start polling GPU counters in a daemon thread."""
        self.stop()
        self.seen_active = False
        self._stop_event = threading.Event()
        self._thread = threading.Thread(
            target=self._loop,
            args=(self._stop_event,),
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        """Signal the monitor loop to stop."""
        if self._stop_event is not None:
            self._stop_event.set()
            self._stop_event = None
        self._thread = None

    def _loop(self, stop_event: threading.Event) -> None:
        while not stop_event.is_set():
            metrics = read_windows_gpu_metrics()
            if metrics is not None and not stop_event.is_set():
                util, dedicated_mb = metrics
                is_active = util > 5.0 or dedicated_mb > 256.0
                if is_active:
                    self.seen_active = True
                try:
                    self._on_sample(util, dedicated_mb, is_active)
                except Exception:
                    pass
            stop_event.wait(self._poll_interval_sec)
