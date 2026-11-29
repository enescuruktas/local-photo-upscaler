"""Tkinter desktop UI for Local Photo Upscaler."""

from __future__ import annotations

import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps, ImageTk

from .config import (
    APP_NAME,
    APP_VERSION,
    CANONICAL_PROFILES,
    VALID_GPU_IDS,
    VALID_TILE_SIZES,
    AppSettings,
)
from .gpu_backend import UpscaleCancelledError
from .gpu_monitor import GpuMonitor
from .i18n import tr_text
from .image_io import build_unique_output_path, save_output_image, slugify_filename_part
from .pipeline import LocalUpscaler, UpscaleReport


class UpscalerApp:
    """Thread-safe desktop application for local 2K/4K photo upscaling."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.settings = AppSettings.load()
        self.lang = self.settings.language
        self.upscaler = LocalUpscaler()

        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry("920x620")
        self.root.minsize(820, 540)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._selected_files: list[Path] = []
        self._is_running = False
        self._cancel_event = threading.Event()
        self._gpu_monitor = GpuMonitor(on_sample=self._on_gpu_sample, poll_interval_sec=1.5)
        self._before_photo: ImageTk.PhotoImage | None = None
        self._after_photo: ImageTk.PhotoImage | None = None
        self._last_preview_sizes: tuple[tuple[int, int], tuple[int, int]] | None = None

        self.input_display = tk.StringVar()
        self.output_dir = tk.StringVar(value=self.settings.output_dir)
        self.target = tk.StringVar(value=self.settings.target)
        self.profile_display = tk.StringVar()
        self.tile_size = tk.StringVar(value=self.settings.tile_size)
        self.gpu_id = tk.StringVar(value=self.settings.gpu_id)
        self.force_4k = tk.BooleanVar(value=self.settings.force_4k)
        self.lang_choice = tk.StringVar(value="Türkçe" if self.lang == "tr" else "English")

        self.status_var = tk.StringVar()
        self.gpu_status_var = tk.StringVar()
        self.gpu_detail_var = tk.StringVar()

        self._build_ui()
        self._apply_language(initial=True)

    def _tr(self, key: str, **kwargs: object) -> str:
        return tr_text(key, self.lang, **kwargs)

    def _build_ui(self) -> None:
        self.container = ttk.Frame(self.root, padding=18)
        self.container.pack(fill="both", expand=True)

        top_bar = ttk.Frame(self.container)
        top_bar.pack(fill="x")
        top_bar.columnconfigure(0, weight=1)

        self.header_title_lbl = ttk.Label(top_bar, font=("Segoe UI", 17, "bold"))
        self.header_title_lbl.grid(row=0, column=0, sticky="w")

        lang_box = ttk.Frame(top_bar)
        lang_box.grid(row=0, column=1, sticky="e")
        self.language_lbl = ttk.Label(lang_box)
        self.language_lbl.pack(side="left", padx=(0, 6))
        lang_combo = ttk.Combobox(
            lang_box,
            textvariable=self.lang_choice,
            values=["English", "Türkçe"],
            state="readonly",
            width=10,
        )
        lang_combo.pack(side="left")
        lang_combo.bind("<<ComboboxSelected>>", self._on_language_changed)

        self.header_subtitle_lbl = ttk.Label(self.container, wraplength=760)
        self.header_subtitle_lbl.pack(anchor="w", pady=(6, 14))

        form = ttk.Frame(self.container)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)

        self.input_lbl = ttk.Label(form)
        self.input_lbl.grid(row=0, column=0, sticky="w", pady=5)
        self.input_entry = ttk.Entry(form, textvariable=self.input_display)
        self.input_entry.grid(row=0, column=1, columnspan=3, sticky="ew", padx=10)
        self.select_files_btn = ttk.Button(form, command=self._pick_inputs)
        self.select_files_btn.grid(row=0, column=4, sticky="ew")

        self.output_lbl = ttk.Label(form)
        self.output_lbl.grid(row=1, column=0, sticky="w", pady=5)
        self.output_entry = ttk.Entry(form, textvariable=self.output_dir)
        self.output_entry.grid(row=1, column=1, columnspan=3, sticky="ew", padx=10)
        self.select_folder_btn = ttk.Button(form, command=self._pick_output)
        self.select_folder_btn.grid(row=1, column=4, sticky="ew")

        self.target_lbl = ttk.Label(form)
        self.target_lbl.grid(row=2, column=0, sticky="w", pady=5)
        ttk.Combobox(
            form,
            textvariable=self.target,
            values=["2K", "4K"],
            state="readonly",
            width=12,
        ).grid(row=2, column=1, sticky="w", padx=10)

        self.profile_lbl = ttk.Label(form)
        self.profile_lbl.grid(row=2, column=2, sticky="e", pady=5, padx=(10, 0))
        self.profile_combo = ttk.Combobox(
            form,
            textvariable=self.profile_display,
            state="readonly",
            width=18,
        )
        self.profile_combo.grid(row=2, column=3, sticky="w", padx=10)

        self.tile_lbl = ttk.Label(form)
        self.tile_lbl.grid(row=3, column=0, sticky="w", pady=5)
        ttk.Combobox(
            form,
            textvariable=self.tile_size,
            values=list(VALID_TILE_SIZES),
            state="readonly",
            width=12,
        ).grid(row=3, column=1, sticky="w", padx=10)

        self.gpu_lbl = ttk.Label(form)
        self.gpu_lbl.grid(row=3, column=2, sticky="e", pady=5, padx=(10, 0))
        ttk.Combobox(
            form,
            textvariable=self.gpu_id,
            values=list(VALID_GPU_IDS),
            state="readonly",
            width=18,
        ).grid(row=3, column=3, sticky="w", padx=10)

        self.force_4k_chk = ttk.Checkbutton(form, variable=self.force_4k)
        self.force_4k_chk.grid(row=4, column=1, columnspan=3, sticky="w", padx=10, pady=(6, 0))

        actions = ttk.Frame(self.container)
        actions.pack(fill="x", pady=14)
        self.start_btn = ttk.Button(actions, command=self._run_upscale)
        self.start_btn.pack(side="left")

        self.cancel_btn = ttk.Button(actions, command=self._cancel_upscale, state="disabled")
        self.cancel_btn.pack(side="left", padx=(8, 0))

        self.open_output_btn = ttk.Button(actions, command=self._open_output_folder)
        self.open_output_btn.pack(side="right")

        self.progress = ttk.Progressbar(actions, mode="indeterminate", length=180)
        self.progress.pack(side="left", padx=16)

        self.gpu_frame = ttk.LabelFrame(self.container)
        self.gpu_frame.pack(fill="x", pady=(0, 12))
        ttk.Label(
            self.gpu_frame,
            textvariable=self.gpu_status_var,
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", padx=10, pady=(8, 2))
        ttk.Label(
            self.gpu_frame,
            textvariable=self.gpu_detail_var,
            wraplength=760,
        ).pack(anchor="w", padx=10, pady=(0, 8))

        bottom_row = ttk.Frame(self.container)
        bottom_row.pack(fill="both", expand=True)
        bottom_row.columnconfigure(0, weight=3)
        bottom_row.columnconfigure(1, weight=2)
        bottom_row.rowconfigure(0, weight=1)

        self.log_frame = ttk.LabelFrame(bottom_row)
        self.log_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.log = tk.Text(self.log_frame, wrap="word", height=11, font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, padx=8, pady=8)

        self.preview_frame = ttk.LabelFrame(bottom_row)
        self.preview_frame.grid(row=0, column=1, sticky="nsew")
        preview_cols = ttk.Frame(self.preview_frame)
        preview_cols.pack(fill="both", expand=True, padx=8, pady=8)
        preview_cols.columnconfigure(0, weight=1)
        preview_cols.columnconfigure(1, weight=1)

        self.before_title_lbl = ttk.Label(preview_cols, anchor="center")
        self.before_title_lbl.grid(row=0, column=0, sticky="ew")
        self.after_title_lbl = ttk.Label(preview_cols, anchor="center")
        self.after_title_lbl.grid(row=0, column=1, sticky="ew")

        self.before_img_lbl = ttk.Label(preview_cols, anchor="center")
        self.before_img_lbl.grid(row=1, column=0, sticky="nsew", padx=(0, 4), pady=(6, 0))
        self.after_img_lbl = ttk.Label(preview_cols, anchor="center")
        self.after_img_lbl.grid(row=1, column=1, sticky="nsew", padx=(4, 0), pady=(6, 0))

        self.preview_hint_lbl = ttk.Label(self.preview_frame, anchor="center", wraplength=260)
        self.preview_hint_lbl.pack(pady=(0, 6))

        ttk.Label(self.container, textvariable=self.status_var).pack(anchor="w", pady=(8, 0))

    def _profile_display_values(self) -> list[str]:
        return [self._tr(f"profile_{name}") for name in CANONICAL_PROFILES]

    def _selected_canonical_profile(self) -> str:
        displayed = self.profile_display.get()
        for name in CANONICAL_PROFILES:
            if self._tr(f"profile_{name}") == displayed:
                return name
        return "Auto"

    def _apply_language(self, initial: bool = False) -> None:
        current_canonical = self.settings.profile if initial else self._selected_canonical_profile()

        self.header_title_lbl.configure(text=self._tr("header_title"))
        self.header_subtitle_lbl.configure(text=self._tr("header_subtitle"))
        self.language_lbl.configure(text=self._tr("language_label"))
        self.input_lbl.configure(text=self._tr("input_label"))
        self.output_lbl.configure(text=self._tr("output_label"))
        self.target_lbl.configure(text=self._tr("target_label"))
        self.profile_lbl.configure(text=self._tr("profile_label"))
        self.tile_lbl.configure(text=self._tr("tile_label"))
        self.gpu_lbl.configure(text=self._tr("gpu_label"))
        self.select_files_btn.configure(text=self._tr("select_files"))
        self.select_folder_btn.configure(text=self._tr("select_folder"))
        self.force_4k_chk.configure(text=self._tr("force_4k"))
        self.start_btn.configure(text=self._tr("start_btn"))
        self.cancel_btn.configure(text=self._tr("cancel_btn"))
        self.open_output_btn.configure(text=self._tr("open_output_btn"))
        self.gpu_frame.configure(text=self._tr("gpu_frame"))
        self.log_frame.configure(text=self._tr("log_frame"))
        self.preview_frame.configure(text=self._tr("preview_frame"))
        if self._last_preview_sizes is not None:
            src_sz, dst_sz = self._last_preview_sizes
            self.before_title_lbl.configure(text=self._tr("preview_before", w=src_sz[0], h=src_sz[1]))
            self.after_title_lbl.configure(text=self._tr("preview_after", w=dst_sz[0], h=dst_sz[1]))
            self.preview_hint_lbl.configure(text="")
        else:
            self.before_title_lbl.configure(text="")
            self.after_title_lbl.configure(text="")
            self.preview_hint_lbl.configure(text=self._tr("preview_empty"))

        self.profile_combo.configure(values=self._profile_display_values())
        self.profile_display.set(self._tr(f"profile_{current_canonical}"))

        if not self._is_running:
            self.status_var.set(self._tr("status_ready"))
            self.gpu_status_var.set(self._tr("gpu_ready"))
            self.gpu_detail_var.set(self._tr("gpu_waiting"))

    def _on_language_changed(self, _event: object) -> None:
        new_lang = "tr" if self.lang_choice.get() == "Türkçe" else "en"
        if new_lang != self.lang:
            current_profile = self._selected_canonical_profile()
            self.lang = new_lang
            self.settings.language = new_lang
            self.settings.profile = current_profile
            self._apply_language(initial=True)
            self._save_settings()

    def _save_settings(self) -> None:
        self.settings.language = self.lang
        self.settings.output_dir = self.output_dir.get().strip() or str(Path.cwd() / "outputs")
        self.settings.target = self.target.get()
        self.settings.profile = self._selected_canonical_profile()
        self.settings.force_4k = self.force_4k.get()
        self.settings.tile_size = self.tile_size.get()
        self.settings.gpu_id = self.gpu_id.get()
        try:
            self.settings.save()
        except Exception:
            pass

    def _pick_inputs(self) -> None:
        paths = filedialog.askopenfilenames(
            title=self._tr("select_files"),
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff")],
        )
        if not paths:
            return
        self._selected_files = [Path(p) for p in paths]
        if len(self._selected_files) == 1:
            self.input_display.set(str(self._selected_files[0]))
        else:
            self.input_display.set(f"{len(self._selected_files)} files: {self._selected_files[0].parent}")

    def _pick_output(self) -> None:
        path = filedialog.askdirectory(title=self._tr("select_folder"))
        if path:
            self.output_dir.set(path)
            self._save_settings()

    def _open_output_folder(self) -> None:
        folder = Path(self.output_dir.get().strip() or str(Path.cwd() / "outputs"))
        folder.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(folder))  # type: ignore[attr-defined]
        except Exception as exc:
            messagebox.showerror(self._tr("error_title"), str(exc))

    def _resolve_input_files(self) -> list[Path]:
        if self._selected_files:
            return self._selected_files
        raw = self.input_display.get().strip()
        if raw:
            return [Path(raw)]
        return []

    def _set_running_state(self, running: bool) -> None:
        self._is_running = running
        self.start_btn.configure(state="disabled" if running else "normal")
        self.cancel_btn.configure(state="normal" if running else "disabled")
        self.select_files_btn.configure(state="disabled" if running else "normal")
        self.select_folder_btn.configure(state="disabled" if running else "normal")
        if running:
            self.progress.start(12)
        else:
            self.progress.stop()

    def _run_upscale(self) -> None:
        if self._is_running:
            return
        files = self._resolve_input_files()
        if not files:
            messagebox.showerror(self._tr("missing_input_title"), self._tr("missing_input_msg"))
            return
        out_dir_text = self.output_dir.get().strip()
        if not out_dir_text:
            messagebox.showerror(self._tr("invalid_output_title"), self._tr("invalid_output_msg"))
            return

        self._save_settings()
        self._cancel_event.clear()
        self._set_running_state(True)
        self.status_var.set(self._tr("status_processing", current=1, total=len(files)))
        self.gpu_status_var.set(self._tr("gpu_checking"))
        self.gpu_detail_var.set(self._tr("gpu_checking_detail"))
        self._append_log(self._tr("batch_start_log", count=len(files)))
        self._gpu_monitor.start()

        worker = threading.Thread(
            target=self._process_batch,
            args=(
                files,
                Path(out_dir_text),
                self.target.get(),
                self.force_4k.get(),
                self._selected_canonical_profile(),
                self.tile_size.get(),
                self.gpu_id.get(),
            ),
            daemon=True,
        )
        worker.start()

    def _cancel_upscale(self) -> None:
        if self._is_running:
            self._cancel_event.set()
            self.cancel_btn.configure(state="disabled")
            self.status_var.set(self._tr("status_cancelling"))

    def _process_batch(
        self,
        files: list[Path],
        output_dir: Path,
        target: str,
        force_4k: bool,
        profile: str,
        tile_size: str,
        gpu_id: str,
    ) -> None:
        saved_paths: list[Path] = []
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            total = len(files)
            for idx, input_path in enumerate(files, start=1):
                if self._cancel_event.is_set():
                    raise UpscaleCancelledError("Cancelled")

                self.root.after(
                    0,
                    lambda i=idx, t=total, name=input_path.name: self._on_file_started(i, t, name),
                )

                image, report = self.upscaler.upscale(
                    input_path=input_path,
                    target_label=target,
                    force_4k=force_4k,
                    profile=profile,
                    tile_size=tile_size,
                    gpu_id=gpu_id,
                    cancel_event=self._cancel_event,
                )

                target_suffix = report.applied_target.lower()
                profile_suffix = slugify_filename_part(report.effective_profile)
                scene_suffix = slugify_filename_part(report.scene)
                base_name = f"{input_path.stem}_{profile_suffix}_{scene_suffix}_{target_suffix}"
                output_path = build_unique_output_path(output_dir, base_name, input_path.suffix)
                save_output_image(image, output_path, icc_profile=report.icc_profile)
                saved_paths.append(output_path)

                self.root.after(
                    0,
                    lambda p=output_path, r=report, src=input_path, dst_img=image: (
                        self._log_report(p, r),
                        self._update_preview(src, dst_img, r.source_size, r.output_size),
                    ),
                )

            self.root.after(0, self._on_success, saved_paths, output_dir)
        except UpscaleCancelledError:
            self.root.after(0, self._on_cancelled)
        except Exception as exc:
            self.root.after(0, self._on_error, exc)

    def _on_file_started(self, index: int, total: int, name: str) -> None:
        self.status_var.set(self._tr("status_processing", current=index, total=total))
        self._append_log(self._tr("file_start_log", index=index, total=total, name=name))

    def _log_report(self, output_path: Path, report: UpscaleReport) -> None:
        self._append_log(self._tr("saved_log", path=output_path))
        self._append_log(self._tr("source_log", w=report.source_size[0], h=report.source_size[1]))
        self._append_log(self._tr("output_log", w=report.output_size[0], h=report.output_size[1]))
        self._append_log(
            self._tr(
                "profile_log",
                selected=self._tr(f"profile_{report.profile}"),
                effective=self._tr(f"profile_{report.effective_profile}"),
            )
        )
        self._append_log(self._tr("scene_log", scene=self._tr(f"scene_{report.scene}")))
        self._append_log(
            self._tr(
                "target_log",
                applied=report.applied_target,
                requested=report.requested_target,
                recommended=report.recommended_target,
            )
        )
        self._append_log(self._tr("engine_log", engine=report.engine))
        self._append_log(self._tr("sharpness_log", score=report.sharpness_score))
        for note in report.notes:
            self._append_log(f"- {note}")

    def _update_preview(
        self,
        source_path: Path,
        output_image: Image.Image,
        source_size: tuple[int, int],
        output_size: tuple[int, int],
    ) -> None:
        """Render lightweight side-by-side Before/After thumbnails using Pillow ImageTk."""
        try:
            with Image.open(source_path) as raw:
                before = ImageOps.exif_transpose(raw).convert("RGB")
            before.thumbnail((150, 150), Image.Resampling.LANCZOS)
            after = output_image.convert("RGB")
            after.thumbnail((150, 150), Image.Resampling.LANCZOS)

            self._before_photo = ImageTk.PhotoImage(before)
            self._after_photo = ImageTk.PhotoImage(after)
            self.before_img_lbl.configure(image=self._before_photo)
            self.after_img_lbl.configure(image=self._after_photo)
            self._last_preview_sizes = (source_size, output_size)
            self.before_title_lbl.configure(
                text=self._tr("preview_before", w=source_size[0], h=source_size[1])
            )
            self.after_title_lbl.configure(
                text=self._tr("preview_after", w=output_size[0], h=output_size[1])
            )
            self.preview_hint_lbl.configure(text="")
        except Exception:
            pass

    def _on_success(self, saved_paths: list[Path], output_dir: Path) -> None:
        self._gpu_monitor.stop()
        self._set_running_state(False)
        self.status_var.set(self._tr("status_done"))
        if self._gpu_monitor.seen_active:
            self.gpu_status_var.set(self._tr("gpu_done_active"))
            self.gpu_detail_var.set(self._tr("gpu_done_active_detail"))
        else:
            self.gpu_status_var.set(self._tr("gpu_done_unknown"))
            self.gpu_detail_var.set(self._tr("gpu_done_unknown_detail"))

        if len(saved_paths) == 1:
            messagebox.showinfo(self._tr("done_title"), self._tr("done_single_msg", path=saved_paths[0]))
        else:
            messagebox.showinfo(
                self._tr("done_title"),
                self._tr("done_batch_msg", count=len(saved_paths), folder=output_dir),
            )

    def _on_cancelled(self) -> None:
        self._gpu_monitor.stop()
        self._set_running_state(False)
        self.status_var.set(self._tr("status_cancelled"))
        self.gpu_status_var.set(self._tr("gpu_ready"))
        self.gpu_detail_var.set(self._tr("gpu_waiting"))
        self._append_log(self._tr("cancelled_log"))

    def _on_error(self, exc: Exception) -> None:
        self._gpu_monitor.stop()
        self._set_running_state(False)
        self.status_var.set(self._tr("status_error"))
        self.gpu_status_var.set(self._tr("gpu_failed"))
        self.gpu_detail_var.set(self._tr("gpu_failed_detail"))
        self._append_log(self._tr("error_log", error=exc))
        messagebox.showerror(self._tr("error_title"), str(exc))

    def _on_gpu_sample(self, util: float, dedicated_mb: float, is_active: bool) -> None:
        def _update() -> None:
            if not self._is_running:
                return
            if is_active:
                self.gpu_status_var.set(self._tr("gpu_active", util=util))
                self.gpu_detail_var.set(self._tr("gpu_active_vram", vram=dedicated_mb))
            else:
                self.gpu_status_var.set(self._tr("gpu_idle"))
                self.gpu_detail_var.set(self._tr("gpu_idle_detail", util=util, vram=dedicated_mb))

        self.root.after(0, _update)

    def _append_log(self, line: str) -> None:
        self.log.insert("end", f"{line}\n")
        self.log.see("end")

    def _on_close(self) -> None:
        self._cancel_event.set()
        self._gpu_monitor.stop()
        self._save_settings()
        self.root.destroy()


def main() -> None:
    """Launch the Tkinter desktop application."""
    root = tk.Tk()
    style = ttk.Style()
    if "vista" in style.theme_names():
        style.theme_use("vista")
    UpscalerApp(root)
    root.mainloop()
