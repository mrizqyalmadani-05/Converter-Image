"""Antarmuka GUI Tkinter untuk Image Converter."""

from __future__ import annotations

import ctypes
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from converter.core import (
    SUPPORTED_INPUT_EXTENSIONS,
    ConversionResult,
    ConversionSettings,
    collect_images,
    convert_file,
    format_bytes,
)
from converter.formats import format_by_label, format_labels

try:  # Drag & drop bersifat opsional.
    from tkinterdnd2 import DND_FILES, TkinterDnD

    DND_AVAILABLE = True
    _BaseWindow = TkinterDnD.Tk
except Exception:  # pragma: no cover - hanya bergantung pada lingkungan
    DND_FILES = None  # type: ignore[assignment]
    TkinterDnD = None  # type: ignore[assignment]
    DND_AVAILABLE = False
    _BaseWindow = tk.Tk


# Palet warna.
BG = "#f3f5f7"
CARD = "#ffffff"
ACCENT = "#0f766e"
ACCENT_DARK = "#115e59"
ACCENT_SOFT = "#f0fdfa"
ACCENT_BORDER = "#99f6e4"
TEXT = "#0f172a"
MUTED = "#64748b"
BORDER = "#e2e8f0"
SUCCESS = "#15803d"
DANGER = "#b91c1c"


def _enable_high_dpi() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


class ConverterApp(_BaseWindow):
    """Jendela utama aplikasi."""

    def __init__(self) -> None:
        super().__init__()

        self.title("Image Converter")
        self.configure(bg=BG)
        self.geometry("1020x720")
        self.minsize(880, 630)

        self._files: list[Path] = []
        self._seen: set[Path] = set()
        self._iid_by_path: dict[Path, str] = {}
        self._worker: threading.Thread | None = None
        self._queue: queue.Queue = queue.Queue()
        self._busy = False

        self.format_var = tk.StringVar(value="JPG / JPEG")
        self.quality_var = tk.DoubleVar(value=90)
        self.quality_label_var = tk.StringVar(value="90")
        self.width_var = tk.StringVar()
        self.height_var = tk.StringVar()
        self.aspect_var = tk.BooleanVar(value=True)
        self.output_var = tk.StringVar(value=str(self._default_output_dir()))
        self.overwrite_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Tambahkan gambar untuk memulai.")
        self.count_var = tk.StringVar(value="0 file")

        self._build_ui()
        self._configure_styles()
        self._setup_dnd()
        self._on_format_change()
        self._center_window()

    # ------------------------------------------------------------------ UI
    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", font=("Segoe UI", 10), background=BG, foreground=TEXT)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("TButton", padding=(12, 7), borderwidth=0, font=("Segoe UI", 10))
        style.map(
            "TButton",
            background=[("active", "#e2e8f0"), ("disabled", "#eef2f6")],
            foreground=[("disabled", "#94a3b8")],
        )
        style.configure(
            "Treeview",
            background=CARD,
            fieldbackground=CARD,
            foreground=TEXT,
            rowheight=30,
            borderwidth=0,
        )
        style.configure(
            "Treeview.Heading",
            background="#eef2f6",
            foreground=MUTED,
            font=("Segoe UI Semibold", 9),
            padding=(6, 6),
            borderwidth=0,
        )
        style.map(
            "Treeview",
            background=[("selected", "#ccfbf1")],
            foreground=[("selected", TEXT)],
        )
        style.configure(
            "Horizontal.TProgressbar",
            troughcolor="#e2e8f0",
            background=ACCENT,
            thickness=9,
            borderwidth=0,
        )

    def _build_ui(self) -> None:
        outer = ttk.Frame(self)
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg=ACCENT)
        header.pack(fill="x")
        header_inner = tk.Frame(header, bg=ACCENT)
        header_inner.pack(fill="x", padx=28, pady=18)
        tk.Label(
            header_inner,
            text="Image Converter",
            bg=ACCENT,
            fg="white",
            font=("Segoe UI Semibold", 22),
        ).pack(anchor="w")
        tk.Label(
            header_inner,
            text="Konversi format, ubah ukuran, dan proses banyak gambar sekaligus.",
            bg=ACCENT,
            fg="#ccfbf1",
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(2, 0))

        body = ttk.Frame(outer, padding=18)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, minsize=340)
        body.rowconfigure(0, weight=1)

        self._build_file_card(body)
        self._build_settings_card(body)
        self._build_footer(outer)

    def _build_file_card(self, parent: ttk.Frame) -> None:
        card = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        pad = tk.Frame(card, bg=CARD)
        pad.pack(fill="both", expand=True, padx=16, pady=16)

        if DND_AVAILABLE:
            drop_text = "Seret & lepas gambar ke sini\natau klik untuk memilih file"
        else:
            drop_text = "Klik untuk memilih file gambar\n(drag & drop butuh paket tkinterdnd2)"
        self.drop_zone = tk.Label(
            pad,
            text=drop_text,
            bg=ACCENT_SOFT,
            fg=ACCENT,
            font=("Segoe UI Semibold", 11),
            justify="center",
            padx=12,
            pady=18,
            highlightbackground=ACCENT_BORDER,
            highlightthickness=2,
            cursor="hand2",
        )
        self.drop_zone.pack(fill="x")
        self.drop_zone.bind("<Button-1>", lambda _event: self._add_files())

        toolbar = tk.Frame(pad, bg=CARD)
        toolbar.pack(fill="x", pady=(12, 8))

        self.add_files_btn = ttk.Button(toolbar, text="+ Tambah File", command=self._add_files)
        self.add_files_btn.pack(side="left")
        self.add_folder_btn = ttk.Button(
            toolbar, text="+ Tambah Folder", command=self._add_folder
        )
        self.add_folder_btn.pack(side="left", padx=(6, 0))

        self.clear_btn = ttk.Button(toolbar, text="Bersihkan", command=self._clear_files)
        self.clear_btn.pack(side="right")
        self.remove_btn = ttk.Button(toolbar, text="Hapus", command=self._remove_selected)
        self.remove_btn.pack(side="right", padx=(0, 6))

        tk.Label(
            pad,
            textvariable=self.count_var,
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        tree_wrap = tk.Frame(pad, bg=CARD)
        tree_wrap.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(
            tree_wrap,
            columns=("name", "size", "status"),
            show="headings",
            selectmode="extended",
        )
        self.tree.heading("name", text="Nama Berkas", anchor="w")
        self.tree.heading("size", text="Ukuran", anchor="e")
        self.tree.heading("status", text="Status", anchor="w")
        self.tree.column("name", width=360, minwidth=180, anchor="w")
        self.tree.column("size", width=90, minwidth=70, anchor="e", stretch=False)
        self.tree.column("status", width=100, minwidth=80, anchor="w", stretch=False)
        self.tree.tag_configure("ok", foreground=SUCCESS)
        self.tree.tag_configure("fail", foreground=DANGER)

        scrollbar = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<Delete>", lambda _event: self._remove_selected())

    def _build_settings_card(self, parent: ttk.Frame) -> None:
        card = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        card.grid(row=0, column=1, sticky="nsew")

        bottom = tk.Frame(card, bg=CARD)
        bottom.pack(side="bottom", fill="x", padx=16, pady=16)

        content = tk.Frame(card, bg=CARD)
        content.pack(side="top", fill="both", expand=True, padx=16, pady=16)

        tk.Label(
            content, text="Format Output", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10)
        ).pack(anchor="w")
        self.format_combo = ttk.Combobox(
            content,
            textvariable=self.format_var,
            values=format_labels(),
            state="readonly",
        )
        self.format_combo.pack(fill="x", pady=(5, 16))
        self.format_combo.bind("<<ComboboxSelected>>", self._on_format_change)

        quality_head = tk.Frame(content, bg=CARD)
        quality_head.pack(fill="x")
        tk.Label(
            quality_head, text="Kualitas", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10)
        ).pack(side="left")
        tk.Label(
            quality_head,
            textvariable=self.quality_label_var,
            bg=CARD,
            fg=ACCENT,
            font=("Segoe UI Semibold", 10),
        ).pack(side="right")

        self.quality_scale = ttk.Scale(
            content,
            from_=1,
            to=100,
            variable=self.quality_var,
            command=self._on_quality_change,
        )
        self.quality_scale.pack(fill="x", pady=(5, 2))
        self.quality_hint = tk.Label(
            content,
            text="Berlaku untuk JPG dan WebP",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        )
        self.quality_hint.pack(fill="x", pady=(0, 16))

        tk.Label(
            content, text="Ukuran (opsional)", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10)
        ).pack(anchor="w")
        dim_row = tk.Frame(content, bg=CARD)
        dim_row.pack(fill="x", pady=(5, 6))
        dim_row.columnconfigure(0, weight=1)
        dim_row.columnconfigure(2, weight=1)

        tk.Label(dim_row, text="Lebar (px)", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).grid(
            row=0, column=0, sticky="w"
        )
        self.width_entry = tk.Entry(
            dim_row,
            textvariable=self.width_var,
            relief="solid",
            bd=1,
            highlightthickness=0,
            font=("Segoe UI", 10),
        )
        self.width_entry.grid(row=1, column=0, sticky="ew", pady=(3, 0), ipady=4)

        tk.Label(dim_row, text="x", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).grid(
            row=1, column=1, padx=8, pady=(3, 0)
        )

        tk.Label(dim_row, text="Tinggi (px)", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).grid(
            row=0, column=2, sticky="w"
        )
        self.height_entry = tk.Entry(
            dim_row,
            textvariable=self.height_var,
            relief="solid",
            bd=1,
            highlightthickness=0,
            font=("Segoe UI", 10),
        )
        self.height_entry.grid(row=1, column=2, sticky="ew", pady=(3, 0), ipady=4)

        self.aspect_check = ttk.Checkbutton(
            content, text="Pertahankan rasio aspek", variable=self.aspect_var
        )
        self.aspect_check.pack(anchor="w", pady=(2, 0))
        tk.Label(
            content,
            text="Kosongkan lebar/tinggi untuk memakai ukuran asli.",
            bg=CARD,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", pady=(0, 16))

        tk.Label(
            content, text="Folder Output", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 10)
        ).pack(anchor="w")
        out_row = tk.Frame(content, bg=CARD)
        out_row.pack(fill="x", pady=(5, 16))
        self.output_entry = tk.Entry(
            out_row,
            textvariable=self.output_var,
            relief="solid",
            bd=1,
            highlightthickness=0,
            font=("Segoe UI", 10),
        )
        self.output_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.browse_btn = ttk.Button(out_row, text="Pilih", command=self._choose_output)
        self.browse_btn.pack(side="left", padx=(6, 0))

        self.overwrite_check = ttk.Checkbutton(
            content, text="Timpa berkas yang sudah ada", variable=self.overwrite_var
        )
        self.overwrite_check.pack(anchor="w")

        self.convert_button = tk.Button(
            bottom,
            text="Konversi Sekarang",
            command=self._start_conversion,
            bg=ACCENT,
            fg="white",
            activebackground=ACCENT_DARK,
            activeforeground="white",
            disabledforeground="#d1fae5",
            relief="flat",
            bd=0,
            font=("Segoe UI Semibold", 11),
            padx=16,
            pady=10,
            cursor="hand2",
        )
        self.convert_button.pack(fill="x")

        self._busy_widgets = [
            self.add_files_btn,
            self.add_folder_btn,
            self.remove_btn,
            self.clear_btn,
            self.format_combo,
            self.quality_scale,
            self.width_entry,
            self.height_entry,
            self.aspect_check,
            self.output_entry,
            self.browse_btn,
            self.overwrite_check,
            self.convert_button,
        ]

    def _build_footer(self, parent: ttk.Frame) -> None:
        footer = ttk.Frame(parent, padding=(18, 0, 18, 14))
        footer.pack(fill="x")

        self.progress = ttk.Progressbar(footer, mode="determinate", maximum=1, value=0)
        self.progress.pack(fill="x", pady=(0, 8))

        status_row = tk.Frame(footer, bg=BG)
        status_row.pack(fill="x")
        self.status_label = tk.Label(
            status_row,
            textvariable=self.status_var,
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        )
        self.status_label.pack(side="left", fill="x", expand=True)
        self.open_output_btn = ttk.Button(
            status_row, text="Buka Folder Output", command=self._open_output
        )
        self.open_output_btn.pack(side="right")
        self.open_output_btn.state(["disabled"])

    def _center_window(self) -> None:
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        x = max(0, (screen_width - width) // 2)
        y = max(0, (screen_height - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    @staticmethod
    def _default_output_dir() -> Path:
        pictures = Path.home() / "Pictures"
        base = pictures if pictures.is_dir() else Path.home()
        return base / "Image Converter"

    # --------------------------------------------------------------- events
    def _on_quality_change(self, value: str) -> None:
        try:
            self.quality_label_var.set(str(int(round(float(value)))))
        except (TypeError, ValueError):
            pass

    def _on_format_change(self, _event: object | None = None) -> None:
        if self._busy:
            return
        fmt = format_by_label(self.format_var.get())
        if fmt.supports_quality:
            self.quality_scale.state(["!disabled"])
            self.quality_hint.configure(text="Berlaku untuk JPG dan WebP")
        else:
            self.quality_scale.state(["disabled"])
            self.quality_hint.configure(
                text=f"{fmt.label} tidak memakai pengaturan kualitas."
            )

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        for widget in self._busy_widgets:
            try:
                if isinstance(widget, ttk.Widget):
                    widget.state(["!disabled"] if not busy else ["disabled"])
                else:
                    widget.configure(state="normal" if not busy else "disabled")
            except tk.TclError:
                continue
        if not busy:
            self._on_format_change()

    # ------------------------------------------------------------- file list
    def _add_files(self) -> None:
        if self._busy:
            return
        patterns = " ".join(f"*{ext}" for ext in sorted(SUPPORTED_INPUT_EXTENSIONS))
        paths = filedialog.askopenfilenames(
            parent=self,
            title="Pilih gambar",
            filetypes=[("Berkas gambar", patterns), ("Semua berkas", "*.*")],
        )
        if paths:
            self._add_paths(list(paths))

    def _add_folder(self) -> None:
        if self._busy:
            return
        folder = filedialog.askdirectory(parent=self, title="Pilih folder gambar")
        if folder:
            self._add_paths([folder])

    def _add_paths(self, paths: list[str]) -> None:
        added = 0
        skipped = 0

        for raw in paths:
            path = Path(raw)
            if path.is_dir():
                candidates = collect_images(path)
            elif path.is_file() and path.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS:
                candidates = [path]
            else:
                skipped += 1
                continue

            for candidate in candidates:
                try:
                    key = candidate.resolve()
                except OSError:
                    key = candidate
                if key in self._seen:
                    continue
                self._seen.add(key)
                self._files.append(candidate)
                added += 1

        if added:
            self._refresh_tree()
            self.status_var.set(f"{added} berkas ditambahkan.")
        elif skipped:
            messagebox.showwarning(
                "Format Tidak Didukung",
                "Berkas yang dipilih bukan gambar yang didukung.\n"
                "Format: JPG, PNG, WebP, BMP, GIF, TIFF, ICO.",
                parent=self,
            )
        else:
            messagebox.showinfo(
                "Tidak Ada Berkas Baru",
                "Semua berkas yang dipilih sudah ada di daftar.",
                parent=self,
            )

    def _refresh_tree(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self._iid_by_path.clear()

        for path in sorted(self._files, key=lambda item: item.name.lower()):
            try:
                size_text = format_bytes(path.stat().st_size)
            except OSError:
                size_text = "-"
            iid = self.tree.insert("", "end", values=(path.name, size_text, "Menunggu"))
            self._iid_by_path[path] = iid

        self._update_count()

    def _update_count(self) -> None:
        total = 0
        for path in self._files:
            try:
                total += path.stat().st_size
            except OSError:
                continue
        self.count_var.set(f"{len(self._files)} berkas • {format_bytes(total)}")

    def _remove_selected(self) -> None:
        if self._busy:
            return
        selected = self.tree.selection()
        if not selected:
            return
        for iid in selected:
            path = self._iid_by_path.get(iid)
            if path is None:
                continue
            if path in self._files:
                self._files.remove(path)
            try:
                self._seen.discard(path.resolve())
            except OSError:
                self._seen.discard(path)
        self._refresh_tree()
        self.status_var.set(f"{len(self._files)} berkas tersisa.")

    def _clear_files(self) -> None:
        if self._busy or not self._files:
            return
        self._files.clear()
        self._seen.clear()
        self._refresh_tree()
        self.status_var.set("Daftar berkas dibersihkan.")

    def _choose_output(self) -> None:
        if self._busy:
            return
        initial = self.output_var.get().strip() or str(Path.home())
        folder = filedialog.askdirectory(
            parent=self, title="Pilih folder output", initialdir=initial
        )
        if folder:
            self.output_var.set(folder)

    # ------------------------------------------------------------- conversion
    @staticmethod
    def _parse_dimension(value: str, label: str) -> int | None:
        text = value.strip()
        if not text:
            return None
        try:
            number = int(text)
        except ValueError:
            raise ValueError(f"{label} harus berupa angka bulat.") from None
        if number < 1:
            raise ValueError(f"{label} harus lebih besar dari 0.")
        return number

    def _start_conversion(self) -> None:
        if self._busy or (self._worker is not None and self._worker.is_alive()):
            return

        files = list(self._files)
        if not files:
            messagebox.showinfo(
                "Belum Ada Berkas",
                "Tambahkan gambar terlebih dahulu sebelum mengonversi.",
                parent=self,
            )
            return

        try:
            output_format = format_by_label(self.format_var.get())
            quality = int(round(self.quality_var.get()))
            width = self._parse_dimension(self.width_var.get(), "Lebar")
            height = self._parse_dimension(self.height_var.get(), "Tinggi")
        except ValueError as exc:
            messagebox.showerror("Pengaturan Tidak Valid", str(exc), parent=self)
            return

        output_text = self.output_var.get().strip()
        if not output_text:
            messagebox.showerror(
                "Folder Output Kosong",
                "Pilih folder output terlebih dahulu.",
                parent=self,
            )
            return

        output_dir = Path(output_text).expanduser()
        if not output_dir.is_absolute():
            output_dir = Path.cwd() / output_dir

        try:
            output_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror(
                "Folder Output Tidak Valid",
                f"Tidak dapat membuat folder output:\n{exc}",
                parent=self,
            )
            return

        settings = ConversionSettings(
            fmt=output_format.key,
            output_dir=output_dir,
            quality=quality,
            width=width,
            height=height,
            overwrite=self.overwrite_var.get(),
            preserve_aspect=self.aspect_var.get(),
        )

        self.output_var.set(str(output_dir))
        self.progress.configure(maximum=len(files), value=0)
        self.status_var.set(f"Mengonversi 0/{len(files)}...")
        self.open_output_btn.state(["disabled"])

        for iid in self.tree.get_children():
            self.tree.set(iid, "status", "Menunggu")
            self.tree.item(iid, tags=())

        self._set_busy(True)
        self._worker = threading.Thread(
            target=self._run_worker, args=(files, settings), daemon=True
        )
        self._worker.start()
        self.after(100, self._poll_queue)

    def _run_worker(self, files: list[Path], settings: ConversionSettings) -> None:
        try:
            total = len(files)
            results: list[ConversionResult] = []
            for index, file_path in enumerate(files, start=1):
                result = convert_file(file_path, settings)
                results.append(result)
                self._queue.put(("progress", index, total, result))
            self._queue.put(("done", results, settings.output_dir))
        except Exception as exc:  # pragma: no cover - jaring pengaman
            self._queue.put(("error", str(exc)))

    def _poll_queue(self) -> None:
        finished = False
        try:
            while True:
                message = self._queue.get_nowait()
                kind = message[0]

                if kind == "progress":
                    _, index, total, result = message
                    self.progress.configure(value=index)
                    self.status_var.set(
                        f"Mengonversi {index}/{total}: {result.source.name}"
                    )
                    self._update_result(result)
                elif kind == "done":
                    _, results, output_dir = message
                    self._finish_conversion(results, output_dir)
                    finished = True
                elif kind == "error":
                    self._set_busy(False)
                    self.status_var.set("Konversi gagal.")
                    messagebox.showerror("Konversi Gagal", message[1], parent=self)
                    finished = True
        except queue.Empty:
            pass

        if not finished:
            self.after(100, self._poll_queue)

    def _update_result(self, result: ConversionResult) -> None:
        iid = self._iid_by_path.get(result.source)
        if iid is None:
            return
        self.tree.set(iid, "status", "OK" if result.success else "Gagal")
        self.tree.item(iid, tags=("ok" if result.success else "fail",))

    def _finish_conversion(
        self, results: list[ConversionResult], output_dir: Path
    ) -> None:
        self._set_busy(False)
        self.progress.configure(value=self.progress.cget("maximum"))
        self.open_output_btn.state(["!disabled"])

        success = sum(1 for result in results if result.success)
        failed = len(results) - success
        self.status_var.set(
            f"Selesai: {success} berhasil, {failed} gagal • output: {output_dir}"
        )

        if failed:
            details = "\n".join(
                f"• {result.source.name}: {result.error}"
                for result in results
                if not result.success
            )
            messagebox.showwarning(
                "Konversi Selesai",
                f"{success} berhasil, {failed} gagal.\n\n{details}",
                parent=self,
            )
        else:
            messagebox.showinfo(
                "Konversi Selesai",
                f"{success} gambar berhasil dikonversi.\n\nFolder output:\n{output_dir}",
                parent=self,
            )

    def _open_output(self) -> None:
        text = self.output_var.get().strip()
        if not text:
            return
        path = Path(text).expanduser()
        if not path.exists():
            messagebox.showwarning(
                "Folder Tidak Ditemukan",
                f"Folder output belum ada:\n{path}",
                parent=self,
            )
            return
        try:
            if sys.platform == "win32":
                os.startfile(path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except OSError as exc:
            messagebox.showerror(
                "Tidak Dapat Membuka Folder", str(exc), parent=self
            )

    # ------------------------------------------------------------ drag & drop
    def _setup_dnd(self) -> None:
        if not DND_AVAILABLE:
            return
        for widget in (self, self.drop_zone, self.tree):
            try:
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind("<<Drop>>", self._on_drop)
            except (tk.TclError, AttributeError):
                continue

    def _on_drop(self, event: object) -> object:
        if self._busy:
            return getattr(event, "action", None)
        try:
            paths = list(self.tk.splitlist(event.data))  # type: ignore[attr-defined]
        except (tk.TclError, AttributeError):
            paths = [getattr(event, "data", "")]
        self._add_paths([path for path in paths if path])
        return getattr(event, "action", None)


def run() -> None:
    """Jalankan aplikasi GUI."""

    _enable_high_dpi()
    app = ConverterApp()
    app.mainloop()
