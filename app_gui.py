from __future__ import annotations

import os
import platform
import re
import sys
import threading
import webbrowser
from pathlib import Path
from tkinter import filedialog

def _configure_tcl_tk_env() -> None:
    # If the variables are already configured and valid, keep them.
    tcl_env = os.environ.get("TCL_LIBRARY")
    tk_env = os.environ.get("TK_LIBRARY")
    if tcl_env and tk_env and Path(tcl_env).exists() and Path(tk_env).exists():
        return

    candidates: list[Path] = []

    # PyInstaller onefile extracts resources to _MEIPASS at runtime.
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "tcl")

    # Some frozen layouts keep resources near the executable.
    exe_dir = Path(sys.executable).resolve().parent
    candidates.append(exe_dir / "tcl")
    candidates.append(exe_dir / "_internal" / "tcl")

    # Base Python installation (works when running from a venv).
    base_prefix = Path(getattr(sys, "base_prefix", sys.prefix))
    candidates.append(base_prefix / "tcl")

    # Current interpreter prefix as fallback.
    prefix = Path(sys.prefix)
    if prefix != base_prefix:
        candidates.append(prefix / "tcl")

    for root in candidates:
        tcl_dir = root / "tcl8.6"
        tk_dir = root / "tk8.6"
        init_file = tcl_dir / "init.tcl"
        tk_file = tk_dir / "tk.tcl"
        if init_file.exists() and tk_file.exists():
            os.environ["TCL_LIBRARY"] = str(tcl_dir)
            os.environ["TK_LIBRARY"] = str(tk_dir)
            return


_configure_tcl_tk_env()

import customtkinter as ctk
import requests

from downloader_core import (
    DownloadOptions,
    apply_session_cookies,
    build_session,
    extract_cookie_names,
    is_netscape_cookie_text,
    load_cookie_value,
    load_custom_headers,
    run_download,
    search_campus_aulas,
    validate_course_url,
    validate_session_auth,
)

DISCORD_BG = "#1E1F22"
DISCORD_PANEL = "#2B2D31"
DISCORD_CARD = "#313338"
DISCORD_ACCENT = "#5865F2"
DISCORD_SUCCESS = "#2D7D46"
DISCORD_DANGER = "#C2415D"
DISCORD_WARNING = "#B8832C"
DISCORD_TEXT = "#F2F3F5"
DISCORD_SUBTEXT = "#B5BAC1"
DISCORD_MUTED = "#8D929A"

PROJECT_DIR = Path(__file__).resolve().parent
ASSETS_DIR = PROJECT_DIR / "assets"
SOUNDS_DIR = ASSETS_DIR / "sounds"
FONTS_DIR = ASSETS_DIR / "fonts"


def _resolve_font_family() -> str:
    default_family = "Segoe UI Variable Text" if platform.system() == "Windows" else "Segoe UI"
    if not hasattr(ctk, "FontManager"):
        return default_family

    loaded = False
    for font_file in sorted(FONTS_DIR.glob("*.ttf")):
        try:
            ctk.FontManager.load_font(str(font_file))
            loaded = True
        except Exception:
            continue

    if not loaded:
        for font_file in sorted(FONTS_DIR.glob("*.otf")):
            try:
                ctk.FontManager.load_font(str(font_file))
                loaded = True
            except Exception:
                continue

    if loaded:
        return "gg sans"
    return default_family


FONT_FAMILY = _resolve_font_family()

SOUND_FILES = {
    "success": SOUNDS_DIR / "success.wav",
    "warning": SOUNDS_DIR / "warning.wav",
    "error": SOUNDS_DIR / "error.wav",
    "info": SOUNDS_DIR / "info.wav",
}

TOAST_BG = "#1F2125"
TOAST_BORDER = "#3A3D45"

_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
COOKIE_CHECK_INTERVAL_MS = 5 * 60 * 1000
TOAST_DISPLAY_MS = 3600
TOAST_GAP_MS = 900

YOUTUBE_COOKIES_VIDEO = "https://www.youtube.com/results?search_query=get+cookies.txt+locally+extension"


class ToastManager:
    def __init__(self, parent: ctk.CTkBaseClass) -> None:
        self.parent = parent
        self.active_toasts: list[ctk.CTkFrame] = []
        self.pending_toasts: list[tuple[str, str, str]] = []
        self._advance_after_id: str | None = None

    def show(self, title: str, message: str, kind: str = "info") -> None:
        if hasattr(self.parent, "winfo_exists") and not self.parent.winfo_exists():
            return

        self.pending_toasts.append((title, message, kind))
        if not self.active_toasts:
            self._show_next()

    def _show_next(self) -> None:
        if not self.pending_toasts:
            return

        if self.active_toasts:
            return

        title, message, kind = self.pending_toasts.pop(0)

        accent = {
            "success": DISCORD_SUCCESS,
            "error": DISCORD_DANGER,
            "warning": DISCORD_WARNING,
            "info": DISCORD_ACCENT,
        }.get(kind, DISCORD_ACCENT)

        toast = ctk.CTkFrame(
            self.parent,
            fg_color=TOAST_BG,
            border_width=1,
            border_color=TOAST_BORDER,
            corner_radius=16,
        )
        toast.place(relx=0.985, rely=0.03, anchor="ne")
        toast.configure(width=360, height=0)

        top_bar = ctk.CTkFrame(toast, fg_color=accent, corner_radius=0, height=4)
        top_bar.pack(fill="x", side="top")

        body = ctk.CTkFrame(toast, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=14)

        ctk.CTkLabel(
            body,
            text=title,
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=DISCORD_TEXT,
        ).pack(anchor="w")
        ctk.CTkLabel(
            body,
            text=message,
            wraplength=320,
            justify="left",
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
            text_color=DISCORD_SUBTEXT,
        ).pack(anchor="w", pady=(6, 0))

        self.active_toasts.append(toast)
        self._animate_in(toast)
        toast.after(TOAST_DISPLAY_MS, lambda: self._dismiss_toast(toast))

    def _animate_in(self, toast: ctk.CTkFrame, step: int = 0) -> None:
        if not toast.winfo_exists():
            return
        x = max(0.935, 0.985 - (step * 0.01))
        toast.place_configure(relx=x)
        if step < 4:
            toast.after(18, lambda: self._animate_in(toast, step + 1))

    def _dismiss_toast(self, toast: ctk.CTkFrame) -> None:
        if not toast.winfo_exists():
            return
        toast.destroy()
        self.active_toasts = [item for item in self.active_toasts if item.winfo_exists()]

        if self._advance_after_id is not None:
            try:
                self.parent.after_cancel(self._advance_after_id)
            except Exception:
                pass

        self._advance_after_id = self.parent.after(TOAST_GAP_MS, self._show_next)


class App(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title("Descargador de Materias")
        self.geometry("1180x760")
        self.minsize(1060, 700)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.configure(fg_color=DISCORD_BG)
        self.auth_session: requests.Session | None = None
        self.auth_valid: bool = False
        self.auth_source: str = ""
        self.auth_state: str = "missing"
        self.toast_manager = ToastManager(self)
        self.nav_buttons: dict[str, ctk.CTkButton] = {}

        self._build_layout()
        self._build_sidebar()
        self._build_pages()
        self.show_page("form")
        self.update_cookie_status("missing")
        self.after(COOKIE_CHECK_INTERVAL_MS, self._schedule_cookie_validation)

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color="#111214")
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        self.content = ctk.CTkFrame(self, corner_radius=0, fg_color=DISCORD_BG)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(1, weight=1)

        self.header = ctk.CTkFrame(self.content, corner_radius=0, fg_color="#17181B", height=76)
        self.header.grid(row=0, column=0, sticky="ew")
        self.header.grid_columnconfigure(0, weight=1)

        header_left = ctk.CTkFrame(self.header, fg_color="transparent")
        header_left.pack(side="left", padx=24, pady=14)
        ctk.CTkLabel(
            header_left,
            text="Panel de control",
            font=ctk.CTkFont(family=FONT_FAMILY, size=20, weight="bold"),
            text_color=DISCORD_TEXT,
        ).pack(anchor="w")
        ctk.CTkLabel(
            header_left,
            text="Cookies compartidas, búsqueda y descarga en una sola sesión",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color=DISCORD_MUTED,
        ).pack(anchor="w", pady=(2, 0))

        header_right = ctk.CTkFrame(self.header, fg_color="transparent")
        header_right.pack(side="right", padx=24, pady=14)

        self.cookie_status_label = ctk.CTkLabel(
            header_right,
            text="Cookies: no cargadas",
            fg_color=DISCORD_CARD,
            corner_radius=10,
            padx=12,
            pady=7,
            height=36,
            text_color=DISCORD_TEXT,
        )
        self.cookie_status_label.pack(side="right", padx=(10, 0))

        self.cookie_load_button = ctk.CTkButton(
            header_right,
            text="Cargar cookies",
            fg_color=DISCORD_ACCENT,
            hover_color="#4752C4",
            height=36,
            width=140,
            command=self._header_load_cookies,
        )
        self.cookie_load_button.pack(side="right", padx=(10, 0))

        self.page_container = ctk.CTkScrollableFrame(self.content, corner_radius=0, fg_color=DISCORD_BG)
        self.page_container.grid(row=1, column=0, sticky="nsew")
        self.page_container.grid_columnconfigure(0, weight=1)
        self.page_container.grid_rowconfigure(0, weight=1)

        self.pages: dict[str, ctk.CTkFrame] = {}

    def _build_sidebar(self) -> None:
        title = ctk.CTkLabel(
            self.sidebar,
            text="Descargador",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color=DISCORD_TEXT,
        )
        title.pack(padx=20, pady=(30, 4), anchor="w")

        subtitle = ctk.CTkLabel(
            self.sidebar,
            text="Modo GUI moderno",
            font=ctk.CTkFont(size=13),
            text_color=DISCORD_SUBTEXT,
        )
        subtitle.pack(padx=20, pady=(0, 24), anchor="w")

        self.btn_form = ctk.CTkButton(
            self.sidebar,
            text="Formulario",
            command=lambda: self.show_page("form"),
            fg_color=DISCORD_CARD,
            hover_color="#3D4148",
            anchor="w",
            height=42,
        )
        self.btn_form.pack(fill="x", padx=16, pady=6)
        self.nav_buttons["form"] = self.btn_form

        self.btn_cookies = ctk.CTkButton(
            self.sidebar,
            text="Cargar Cookies",
            command=lambda: self.show_page("cookies"),
            fg_color=DISCORD_CARD,
            hover_color="#3D4148",
            anchor="w",
            height=42,
        )
        self.btn_cookies.pack(fill="x", padx=16, pady=6)
        self.nav_buttons["cookies"] = self.btn_cookies

        self.btn_search = ctk.CTkButton(
            self.sidebar,
            text="Buscador de Aulas",
            command=lambda: self.show_page("search"),
            fg_color=DISCORD_CARD,
            hover_color="#3D4148",
            anchor="w",
            height=42,
        )
        self.btn_search.pack(fill="x", padx=16, pady=6)
        self.nav_buttons["search"] = self.btn_search

        self.btn_about = ctk.CTkButton(
            self.sidebar,
            text="Acerca de",
            command=lambda: self.show_page("about"),
            fg_color=DISCORD_CARD,
            hover_color="#3D4148",
            anchor="w",
            height=42,
        )
        self.btn_about.pack(fill="x", padx=16, pady=6)
        self.nav_buttons["about"] = self.btn_about

    def _build_pages(self) -> None:
        self.pages["form"] = FormPage(self.page_container, self.show_page)
        self.pages["cookies"] = CookiesPage(self.page_container)
        self.pages["search"] = SearchPage(self.page_container)
        self.pages["tutorial"] = TutorialPage(self.page_container)
        self.pages["about"] = AboutPage(self.page_container)

        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")

    def show_page(self, page_name: str) -> None:
        page = self.pages.get(page_name)
        if not page:
            return

        for other_name, other_page in self.pages.items():
            if other_name == page_name:
                other_page.grid()
            else:
                other_page.grid_remove()

        for name, button in self.nav_buttons.items():
            if name == page_name:
                button.configure(fg_color=DISCORD_ACCENT, hover_color="#4752C4")
            else:
                button.configure(fg_color=DISCORD_CARD, hover_color="#3D4148")

    def _header_load_cookies(self) -> None:
        self.show_page("cookies")

    def update_cookie_status(self, state: str, source: str = "") -> None:
        self.auth_state = state
        if source:
            self.auth_source = source

        if state == "missing":
            self.auth_valid = False
            self.cookie_status_label.configure(text="Cookies: no cargadas", fg_color=DISCORD_CARD)
            return

        if state == "loaded":
            self.auth_valid = False
            extra = f" ({self.auth_source})" if self.auth_source else ""
            self.cookie_status_label.configure(text=f"Cookies: cargadas (sin validar){extra}", fg_color=DISCORD_WARNING)
            return

        if state == "valid":
            self.auth_valid = True
            extra = f" ({self.auth_source})" if self.auth_source else ""
            self.cookie_status_label.configure(text=f"Cookies: validas{extra}", fg_color=DISCORD_SUCCESS)
            return

        self.auth_valid = False
        extra = f" ({self.auth_source})" if self.auth_source else ""
        self.cookie_status_label.configure(text=f"Cookies: invalidas{extra}", fg_color=DISCORD_DANGER)

    def verify_loaded_session(self, show_toast: bool = True, strict: bool = False) -> bool:
        """Verifica la sesión. Si strict=False, permanece cargada aunque no valide contra campus."""
        if not self.auth_session:
            self.update_cookie_status("missing")
            if show_toast:
                self.toast_manager.show(
                    "Cookies faltantes",
                    "Necesitas cargar cookies antes de verificar el acceso.",
                    kind="warning",
                )
            return False

        try:
            validate_session_auth(self.auth_session, "https://campus.uvq.edu.ar/", progress=None)
        except Exception as exc:
            if strict:
                # Modo estricto: fallar si no valida
                self.update_cookie_status("invalid")
                if show_toast:
                    self.toast_manager.show("Cookies vencidas", str(exc), kind="error")
                return False
            else:
                # Modo permisivo: solo advertir pero no invalidar
                if show_toast:
                    self.toast_manager.show(
                        "Advertencia de validacion",
                        "No se pudo verificar contra campus, pero las cookies pueden funcionar en descarga.",
                        kind="info",
                    )
                # Las cookies se quedan en "loaded" (cargadas pero sin validacion de campus)
                return False

        self.update_cookie_status("valid")
        if show_toast:
            self.toast_manager.show("Cookies validas", "La sesión sigue funcionando.", kind="success")
        return True

    def _schedule_cookie_validation(self) -> None:
        """Validación silenciosa en background. No invalida si falla, solo actualiza si funciona."""
        try:
            if self.auth_session and self.auth_state in ("loaded", "valid"):
                try:
                    validate_session_auth(self.auth_session, "https://campus.uvq.edu.ar/", progress=None)
                    self.update_cookie_status("valid")  # Actualiza si funciona
                except Exception:
                    # No invalida si falla - puede que campus esté caído o las cookies sean para otro dominio
                    pass
        finally:
            self.after(COOKIE_CHECK_INTERVAL_MS, self._schedule_cookie_validation)

    def set_authenticated_session(self, session: requests.Session, source_label: str = "") -> None:
        self.auth_session = session
        self.auth_source = source_label
        self.update_cookie_status("loaded", source_label)


class FormPage(ctk.CTkFrame):
    def __init__(self, parent: ctk.CTkFrame, show_page_callback):
        super().__init__(parent, fg_color=DISCORD_BG)

        self.show_page_callback = show_page_callback
        self.app = parent.winfo_toplevel()
        self.grid_columnconfigure(0, weight=1)
        
        self.title_label = ctk.CTkLabel(
            self,
            text="Formulario de Descarga",
            font=ctk.CTkFont(family=FONT_FAMILY, size=30, weight="bold"),
            text_color=DISCORD_TEXT,
        )
        self.title_label.grid(row=0, column=0, sticky="w", padx=24, pady=(24, 8))

        self.subtitle_label = ctk.CTkLabel(
            self,
            text="Completa los campos y ejecuta. La app valida URL y cookies antes de descargar.",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14),
            text_color=DISCORD_MUTED,
        )
        self.subtitle_label.grid(row=1, column=0, sticky="w", padx=24, pady=(0, 16))

        self.form_card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        self.form_card.grid(row=2, column=0, sticky="nsew", padx=24, pady=(0, 12))
        self.form_card.grid_columnconfigure(0, weight=1)

        self._build_form()

        self.log_card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        self.log_card.grid(row=3, column=0, sticky="nsew", padx=24, pady=(0, 24))
        self.log_card.grid_columnconfigure(0, weight=1)

        self._build_log()

    def _field_label(self, text: str, row: int) -> None:
        lbl = ctk.CTkLabel(self.form_card, text=text, text_color=DISCORD_TEXT, font=ctk.CTkFont(family=FONT_FAMILY, size=14, weight="bold"))
        lbl.grid(row=row, column=0, sticky="w", padx=18, pady=(14, 6))

    def _build_form(self) -> None:
        row = 0
        self._field_label("Link de la materia", row)
        row += 1
        self.url_entry = ctk.CTkEntry(self.form_card, placeholder_text="https://qoodle.uvq.edu.ar/course/view.php?id=...", height=38)
        self.url_entry.grid(row=row, column=0, sticky="ew", padx=18)

        row += 1
        self._field_label("Nombre de la materia (nombre del .rar)", row)
        row += 1
        self.materia_entry = ctk.CTkEntry(self.form_card, placeholder_text="mate-2", height=38)
        self.materia_entry.grid(row=row, column=0, sticky="ew", padx=18)

        row += 1
        self._field_label("Carpeta donde guardar el archivo final", row)
        row += 1
        save_row = ctk.CTkFrame(self.form_card, fg_color="transparent")
        save_row.grid(row=row, column=0, sticky="ew", padx=18)
        save_row.grid_columnconfigure(0, weight=1)
        self.output_entry = ctk.CTkEntry(save_row, placeholder_text="data", height=36)
        self.output_entry.insert(0, str(Path.cwd() / "data"))
        self.output_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(save_row, text="Elegir", width=100, command=self._pick_output_folder).grid(row=0, column=1)

        row += 1
        self._field_label("Ruta de rar (opcional, si no esta en PATH)", row)
        row += 1
        rar_row = ctk.CTkFrame(self.form_card, fg_color="transparent")
        rar_row.grid(row=row, column=0, sticky="ew", padx=18)
        rar_row.grid_columnconfigure(0, weight=1)
        self.rar_entry = ctk.CTkEntry(rar_row, placeholder_text="C:/Program Files/WinRAR/Rar.exe", height=36)
        self.rar_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(rar_row, text="Buscar", width=100, command=self._pick_rar_file).grid(row=0, column=1)

        row += 1
        self._field_label("Headers HTTP extra (opcional)", row)
        row += 1
        self.headers_box = ctk.CTkTextbox(self.form_card, height=90)
        self.headers_box.grid(row=row, column=0, sticky="ew", padx=18)
        self.headers_box.insert(
            "1.0",
            "Referer: https://qoodle.uvq.edu.ar/course/view.php?id=...\n"
            "Origin: https://qoodle.uvq.edu.ar\n"
            "Sec-Fetch-Site: same-origin",
        )

        row += 1
        action_row = ctk.CTkFrame(self.form_card, fg_color="transparent")
        action_row.grid(row=row, column=0, sticky="ew", padx=18, pady=(12, 16))
        action_row.grid_columnconfigure(0, weight=1)

        self.start_button = ctk.CTkButton(
            action_row,
            text="Iniciar descarga",
            height=44,
            fg_color=DISCORD_ACCENT,
            hover_color="#4752C4",
            command=self._start_download,
        )
        self.start_button.grid(row=0, column=0, sticky="w")

        self.progress = ctk.CTkProgressBar(action_row, width=300)
        self.progress.grid(row=0, column=1, sticky="e")
        self.progress.set(0)

    def _build_log(self) -> None:
        ctk.CTkLabel(
            self.log_card,
            text="Log de ejecucion",
            text_color=DISCORD_TEXT,
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 6))

        self.log_box = ctk.CTkTextbox(self.log_card, height=220)
        self.log_box.configure(
            fg_color="#1B1D21",
            text_color=DISCORD_TEXT,
            border_color=TOAST_BORDER,
            border_width=1,
            corner_radius=12,
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
        )
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        self.log_card.grid_rowconfigure(1, weight=1)
        self.log("App lista. Completa los datos y presiona Iniciar descarga.")



    def _pick_output_folder(self) -> None:
        selected = filedialog.askdirectory(title="Elegir carpeta de salida")
        if selected:
            self.output_entry.delete(0, "end")
            self.output_entry.insert(0, selected)

    def _pick_rar_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="Elegir ejecutable rar",
            filetypes=[("RAR executable", "rar.exe"), ("Todos", "*")],
        )
        if selected:
            self.rar_entry.delete(0, "end")
            self.rar_entry.insert(0, selected)

    def log(self, text: str) -> None:
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    def _toast(self, title: str, message: str, kind: str = "info") -> None:
        toast_manager = getattr(self.app, "toast_manager", None)
        if toast_manager:
            toast_manager.show(title, message, kind=kind)
        else:
            self.log(f"{title}: {message}")

    def _validate_inputs(self) -> tuple[str, str, str, str | None, str | None, str | None] | None:
        url = self.url_entry.get().strip()
        materia = self.materia_entry.get().strip()
        output_dir = self.output_entry.get().strip()
        rar_path = self.rar_entry.get().strip() or None

        if not url:
            self._toast("Falta el link", "Debes ingresar el link de la materia", kind="warning")
            return None

        try:
            validate_course_url(url)
        except ValueError:
            self._toast("URL invalida", "Usa un link https valido de la materia", kind="error")
            return None

        if not materia:
            self._toast("Falta el nombre", "Debes ingresar el nombre de la materia", kind="warning")
            return None

        if not output_dir:
            self._toast("Falta carpeta", "Debes seleccionar una carpeta de salida", kind="warning")
            return None

        headers_raw = self.headers_box.get("1.0", "end").strip() or None
        return url, materia, output_dir, rar_path, headers_raw

    def _start_download(self) -> None:
        validated = self._validate_inputs()
        if validated is None:
            return

        url, materia, output_dir, rar_path, headers_raw = validated

        if self.app.auth_session is None:
            self._toast("Faltan cookies", "Carga las cookies desde el header superior.", kind="warning")
            self.app.show_page("cookies")
            return

        # Intento de validación no bloqueante: si falla, igual dejamos probar la descarga.
        self.app.verify_loaded_session(show_toast=False)

        if self.app.auth_state == "invalid":
            self._toast("Cookies invalidas", "No se pudieron cargar cookies validas. Volve a guardarlas.", kind="error")
            self.app.show_page("cookies")
            return

        # Warning extra si no están validadas
        if self.app.auth_state != "valid":
            self._toast(
                "Advertencia",
                "No se pudo validar contra campus, pero vamos a intentar la descarga igual.",
                kind="warning",
            )

        options = DownloadOptions(
            materia=materia,
            output_dir=output_dir,
            url=url,
            cookie_raw=None,
            cookie_file=None,
            headers_raw=headers_raw,
            rar_path=rar_path,
            session=self.app.auth_session,
        )

        self.start_button.configure(state="disabled", text="Procesando...")
        self.progress.configure(mode="indeterminate")
        self.progress.start()
        self.log("Iniciando proceso...")
        self._toast("Preparando", "Validando acceso y empezando descarga", kind="info")

        thread = threading.Thread(target=self._run_download_thread, args=(options,), daemon=True)
        thread.start()

    def _run_download_thread(self, options: DownloadOptions) -> None:
        try:
            result = run_download(options, progress=self._queue_log)
            self.after(0, lambda: self._on_download_success(result.output_rar, result.downloaded_pdfs))
        except Exception as exc:
            # Capture the error text eagerly because the callback runs after the except scope ends.
            error_text = str(exc)
            self.after(0, lambda error_text=error_text: self._on_download_error(error_text))

    def _queue_log(self, text: str) -> None:
        self.after(0, lambda: self.log(text))

    def _on_download_success(self, output_rar: Path, count: int) -> None:
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(1)
        self.start_button.configure(state="normal", text="Iniciar descarga")
        self.log(f"Listo. Archivo generado: {output_rar}")
        self.log(f"PDFs descargados: {count}")
        self._toast("Completado", f"RAR generado: {output_rar.name}", kind="success")

    def _on_download_error(self, error_text: str) -> None:
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(0)
        self.start_button.configure(state="normal", text="Iniciar descarga")
        self.log(f"Error: {error_text}")
        self._toast("Error", error_text, kind="error")

    def prefill_course(self, url: str, materia: str) -> None:
        self.url_entry.delete(0, "end")
        self.url_entry.insert(0, url)
        self.materia_entry.delete(0, "end")
        self.materia_entry.insert(0, materia)
        self.log(f"Materia cargada desde buscador: {materia}")


class CookiesPage(ctk.CTkFrame):
    def __init__(self, parent: ctk.CTkFrame):
        super().__init__(parent, fg_color=DISCORD_BG)
        self.app = parent.winfo_toplevel()
        self.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(
            self,
            text="Cargar Cookies",
            font=ctk.CTkFont(family=FONT_FAMILY, size=30, weight="bold"),
            text_color=DISCORD_TEXT,
        )
        title.grid(row=0, column=0, sticky="w", padx=24, pady=(24, 8))

        subtitle = ctk.CTkLabel(
            self,
            text="Copia las cookies de tu navegador o carga un archivo cookies.txt para autenticarte.",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14),
            text_color=DISCORD_MUTED,
        )
        subtitle.grid(row=1, column=0, sticky="w", padx=24, pady=(0, 16))

        # Cookie input card
        input_card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        input_card.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 16))
        input_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            input_card,
            text="Cookies",
            font=ctk.CTkFont(family=FONT_FAMILY, size=16, weight="bold"),
            text_color=DISCORD_TEXT,
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(14, 8))

        # Cookie mode selector
        mode_row = ctk.CTkFrame(input_card, fg_color="transparent")
        mode_row.grid(row=1, column=0, sticky="ew", padx=18)
        mode_row.grid_columnconfigure(0, weight=1)

        self.cookie_mode = ctk.StringVar(value="paste")
        self.cookie_segment = ctk.CTkSegmentedButton(
            mode_row,
            values=["Pegar cookie", "Cargar cookies.txt"],
            command=self._on_cookie_mode_change,
            selected_color=DISCORD_ACCENT,
            selected_hover_color="#4752C4",
            unselected_color=DISCORD_CARD,
            unselected_hover_color="#3D4148",
        )
        self.cookie_segment.set("Pegar cookie")
        self.cookie_segment.grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            mode_row,
            text="Ver video",
            command=lambda: webbrowser.open(YOUTUBE_COOKIES_VIDEO),
            fg_color="transparent",
            text_color="#8EA1FF",
            hover_color="#2A2D31",
        ).grid(row=0, column=1, sticky="e")

        # Paste cookie input
        self.cookie_paste_box = ctk.CTkTextbox(input_card, height=100)
        self.cookie_paste_box.grid(row=2, column=0, sticky="ew", padx=18, pady=(10, 0))

        # File cookie input
        self.cookie_file_row = ctk.CTkFrame(input_card, fg_color="transparent")
        self.cookie_file_row.grid(row=2, column=0, sticky="ew", padx=18, pady=(10, 0))
        self.cookie_file_row.grid_columnconfigure(0, weight=1)
        self.cookie_file_entry = ctk.CTkEntry(self.cookie_file_row, placeholder_text="cookies.txt", height=36)
        self.cookie_file_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(self.cookie_file_row, text="Elegir archivo", width=120, command=self._pick_cookie_file).grid(row=0, column=1)
        self.cookie_file_row.grid_remove()

        # Save button
        button_row = ctk.CTkFrame(input_card, fg_color="transparent")
        button_row.grid(row=3, column=0, sticky="ew", padx=18, pady=(16, 18))
        button_row.grid_columnconfigure(0, weight=1)

        self.save_button = ctk.CTkButton(
            button_row,
            text="Guardar Cookies",
            height=44,
            fg_color=DISCORD_ACCENT,
            hover_color="#4752C4",
            command=self._save_cookies,
        )
        self.save_button.grid(row=0, column=0, sticky="ew")

        # Tutorial card
        tutorial_card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        tutorial_card.grid(row=3, column=0, sticky="nsew", padx=24, pady=(0, 24))
        tutorial_card.grid_columnconfigure(0, weight=1)

        tutorial_header = ctk.CTkFrame(tutorial_card, fg_color="transparent")
        tutorial_header.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 10))
        tutorial_header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            tutorial_header,
            text="Guia rapido",
            font=ctk.CTkFont(family=FONT_FAMILY, size=16, weight="bold"),
            text_color=DISCORD_TEXT,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            tutorial_header,
            text="Segui estos pasos para sacar las cookies del navegador.",
            font=ctk.CTkFont(family=FONT_FAMILY, size=12),
            text_color=DISCORD_MUTED,
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        steps_row = ctk.CTkFrame(tutorial_card, fg_color="transparent")
        steps_row.grid(row=1, column=0, sticky="ew", padx=18)
        steps_row.grid_columnconfigure(0, weight=1)
        steps_row.grid_columnconfigure(1, weight=1)

        step_cards = [
            (
                "Pegar cookie directa",
                "1. Abrí un curso con la sesion iniciada.\n2. F12 > Application/Storage > Cookies.\n3. Copiá la cookie en formato nombre=valor.\n4. Tambien podes pegar el bloque completo Netscape HTTP Cookie File.",
            ),
            (
                "Cargar cookies.txt",
                "1. Instalá 'Get cookies.txt LOCALLY'.\n2. Exportá cookies del campus/qoodle.\n3. Cargá el archivo .txt en la app.",
            ),
        ]

        for index, (title_text, body_text) in enumerate(step_cards):
            step_card = ctk.CTkFrame(steps_row, fg_color=DISCORD_CARD, corner_radius=12)
            step_card.grid(row=0, column=index, sticky="nsew", padx=(0, 10) if index == 0 else (10, 0), pady=(0, 12))
            step_card.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                step_card,
                text=title_text,
                font=ctk.CTkFont(family=FONT_FAMILY, size=13, weight="bold"),
                text_color=DISCORD_TEXT,
            ).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 6))

            ctk.CTkLabel(
                step_card,
                text=body_text,
                font=ctk.CTkFont(family=FONT_FAMILY, size=12),
                text_color=DISCORD_SUBTEXT,
                justify="left",
                wraplength=300,
            ).grid(row=1, column=0, sticky="w", padx=14, pady=(0, 12))

        tutorial_text = (
            "Consejo: si usas cookies.txt, exporta solo del navegador donde ya entraste al campus.\n\n"
            "Despues de guardar, la app usa esa sesion para buscar aulas y descargar archivos sin volver a pedirte las cookies."
        )

        tutorial_box = ctk.CTkTextbox(tutorial_card, height=150)
        tutorial_box.configure(
            fg_color="#1B1D21",
            text_color=DISCORD_TEXT,
            border_color=TOAST_BORDER,
            border_width=1,
            corner_radius=12,
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
        )
        tutorial_box.grid(row=2, column=0, sticky="nsew", padx=18, pady=(0, 14))
        tutorial_box.insert("1.0", tutorial_text)
        tutorial_box.configure(state="disabled")

    def _on_cookie_mode_change(self, value: str) -> None:
        if value == "Pegar cookie":
            self.cookie_file_row.grid_remove()
            self.cookie_paste_box.grid()
        else:
            self.cookie_paste_box.grid_remove()
            self.cookie_file_row.grid()

    def _pick_cookie_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="Elegir cookies.txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if selected:
            self.cookie_file_entry.delete(0, "end")
            self.cookie_file_entry.insert(0, selected)

    def _save_cookies(self) -> None:
        cookie_raw = None
        cookie_file = None

        if self.cookie_segment.get() == "Pegar cookie":
            cookie_raw = self.cookie_paste_box.get("1.0", "end").strip() or None
            is_cookie_header = bool(cookie_raw and "=" in cookie_raw)
            is_netscape_text = bool(cookie_raw and is_netscape_cookie_text(cookie_raw))
            if not cookie_raw or (not is_cookie_header and not is_netscape_text):
                self.app.toast_manager.show(
                    "Faltan cookies",
                    "Pega cookies en formato header o bloque Netscape HTTP Cookie File.",
                    kind="warning",
                )
                return
        else:
            cookie_file = self.cookie_file_entry.get().strip() or None
            if not cookie_file:
                self.app.toast_manager.show(
                    "Faltan cookies",
                    "Selecciona un archivo cookies.txt.",
                    kind="warning",
                )
                return
            if not Path(cookie_file).exists():
                self.app.toast_manager.show(
                    "Archivo no encontrado",
                    "El archivo no existe.",
                    kind="error",
                )
                return

        try:
            cookie_value = load_cookie_value(cookie_raw, cookie_file)
            if not cookie_value:
                raise ValueError("Cookies vacias")
            cookie_names = extract_cookie_names(cookie_raw, cookie_file)
            session = build_session(cookie_value, {})
            apply_session_cookies(session, cookie_raw, cookie_file)
            self.app.set_authenticated_session(session, source_label=("cookies.txt" if cookie_file else "cookie directa"))

            has_campus_session = "PHPSESSID" in cookie_names
            has_qoodle_session = any(
                name in cookie_names
                for name in {"MoodleSessionQoodle", "MDL_SSP_SessID", "MDL_SSP_AuthToken"}
            )

            if has_qoodle_session and not has_campus_session:
                self.app.toast_manager.show(
                    "Cookies parciales",
                    "La descarga de materias en qoodle puede funcionar, pero buscador/historial de campus requiere PHPSESSID.",
                    kind="info",
                )
            elif has_campus_session and not has_qoodle_session:
                self.app.toast_manager.show(
                    "Cookies parciales",
                    "Tienes PHPSESSID para campus (buscador/historial), pero para descargar materias suele hacer falta sesión de qoodle.",
                    kind="info",
                )
            
            # Validación no bloqueante: intenta validar pero no falla
            try:
                if self.app.verify_loaded_session(show_toast=False):
                    self.save_button.configure(state="disabled", text="Validando...")
                    self.after(500, lambda: self._on_save_success())
                else:
                    # Cookies guardadas pero validación falló - permitir continuar con warning
                    self.app.toast_manager.show(
                        "Cookies guardadas (con advertencia)",
                        "No se pudo validar la sesion contra campus.uvq.edu.ar. Las cookies pueden estar vencidas.",
                        kind="warning",
                    )
                    self.save_button.configure(state="disabled", text="Guardadas...")
                    self.after(800, lambda: self._on_save_success())
            except Exception:
                # Ni siquiera se pudo validar - pero las cookies están cargadas
                self.app.toast_manager.show(
                    "Cookies guardadas (sin validar)",
                    "No se conectó con campus.uvq.edu.ar. Intentaremos usar las cookies en descarga.",
                    kind="info",
                )
                self.save_button.configure(state="disabled", text="Guardadas...")
                self.after(800, lambda: self._on_save_success())
        except Exception as exc:
            self.app.update_cookie_status("invalid")
            self.app.toast_manager.show(
                "Error",
                str(exc),
                kind="error",
            )

    def _on_save_success(self) -> None:
        self.save_button.configure(state="normal", text="Guardar Cookies")
        self.app.toast_manager.show(
            "Cookies guardadas",
            "Puedes usar el buscador y descargar materias ahora.",
            kind="success",
        )



class SearchPage(ctk.CTkFrame):
    FILTER_LABELS = {
        "Todos": "all",
        "Activas": "aulas_activas",
        "Inactivas": "aulas_inactivas",
        "Tutorias": "salas_tutorias",
        "Especiales": "salas_especiales",
    }

    def __init__(self, parent: ctk.CTkFrame):
        super().__init__(parent, fg_color=DISCORD_BG)

        self.app = parent.winfo_toplevel()
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        title = ctk.CTkLabel(
            self,
            text="Buscador de Aulas",
            font=ctk.CTkFont(family=FONT_FAMILY, size=30, weight="bold"),
            text_color=DISCORD_TEXT,
        )
        title.grid(row=0, column=0, sticky="w", padx=24, pady=(24, 8))

        subtitle = ctk.CTkLabel(
            self,
            text="Busca materias desde campus.uvq.edu.ar usando la sesión compartida de la app.",
            font=ctk.CTkFont(family=FONT_FAMILY, size=14),
            text_color=DISCORD_MUTED,
        )
        subtitle.grid(row=1, column=0, sticky="w", padx=24, pady=(0, 16))

        self.search_card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        self.search_card.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 12))
        self.search_card.grid_columnconfigure(0, weight=1)

        self._build_search_bar()

        self.results_card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        self.results_card.grid(row=3, column=0, sticky="nsew", padx=24, pady=(0, 24))
        self.results_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.results_card,
            text="Resultados",
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=DISCORD_TEXT,
        ).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 6))

        self.results_list = ctk.CTkScrollableFrame(self.results_card, fg_color=DISCORD_PANEL, corner_radius=12)
        self.results_list.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        self.results_card.grid_rowconfigure(1, weight=1)

        self._set_empty_state("Cargá cookies y hacé una búsqueda.")

    def _build_search_bar(self) -> None:
        row = ctk.CTkFrame(self.search_card, fg_color="transparent")
        row.grid(row=0, column=0, sticky="ew", padx=18, pady=18)
        row.grid_columnconfigure(0, weight=1)

        self.query_entry = ctk.CTkEntry(row, placeholder_text="Busqueda opcional (deja vacio para traer todo)", height=38)
        self.query_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.category_combo = ctk.CTkComboBox(
            row,
            values=list(self.FILTER_LABELS.keys()),
            width=160,
            state="readonly",
        )
        self.category_combo.set("Todos")
        self.category_combo.grid(row=0, column=1, padx=(0, 10))

        self.search_button = ctk.CTkButton(
            row,
            text="Buscar",
            height=38,
            fg_color=DISCORD_ACCENT,
            hover_color="#4752C4",
            command=self._run_search,
        )
        self.search_button.grid(row=0, column=2)

    def _set_empty_state(self, message: str) -> None:
        for child in self.results_list.winfo_children():
            child.destroy()

        empty = ctk.CTkFrame(self.results_list, fg_color=DISCORD_CARD, corner_radius=12)
        empty.pack(fill="x", padx=2, pady=2)
        ctk.CTkLabel(
            empty,
            text=message,
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
            text_color=DISCORD_MUTED,
        ).pack(anchor="w", padx=16, pady=16)

    def _render_results(self, results: list) -> None:
        for child in self.results_list.winfo_children():
            child.destroy()

        if not results:
            self._set_empty_state("No se encontraron resultados.")
            return

        for result in results:
            card = ctk.CTkFrame(self.results_list, fg_color=DISCORD_CARD, corner_radius=14)
            card.pack(fill="x", padx=2, pady=8)
            card.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                card,
                text=result.title,
                font=ctk.CTkFont(family=FONT_FAMILY, size=16, weight="bold"),
                text_color=DISCORD_TEXT,
                wraplength=760,
                justify="left",
            ).grid(row=0, column=0, sticky="w", padx=16, pady=(14, 4))

            details = []
            if getattr(result, "docentes", ""):
                details.append(f"Docentes: {result.docentes}")
            if getattr(result, "fecha_inicio", ""):
                details.append(result.fecha_inicio)

            ctk.CTkLabel(
                card,
                text=" • ".join(details) if details else "",
                font=ctk.CTkFont(family=FONT_FAMILY, size=12),
                text_color=DISCORD_MUTED,
                wraplength=760,
                justify="left",
            ).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 12))

            ctk.CTkButton(
                card,
                text="Descargar",
                fg_color=DISCORD_ACCENT,
                hover_color="#4752C4",
                width=140,
                command=lambda url=result.url, title=result.title: self._send_to_form(url, title),
            ).grid(row=0, column=1, rowspan=2, padx=16, pady=16)

    def _send_to_form(self, url: str, title: str) -> None:
        form_page = self.app.pages.get("form")
        if isinstance(form_page, FormPage):
            form_page.prefill_course(url, title)
        self.app.show_page("form")

    def _run_search(self) -> None:
        query = self.query_entry.get().strip()
        selected_filter = self.category_combo.get().strip() or "Todos"
        category = self.FILTER_LABELS.get(selected_filter, "all")

        if not self.app.auth_session:
            self.app.toast_manager.show("Cookies faltantes", "Primero cargá cookies desde el header superior.", kind="warning")
            self.app.show_page("form")
            return

        # Verificación no bloqueante: para campus puede fallar aunque la sesión siga util.
        self.app.verify_loaded_session(show_toast=False)
        if self.app.auth_state == "invalid":
            self.app.toast_manager.show("Cookies invalidas", "Volvé a cargar cookies antes de buscar aulas.", kind="error")
            return

        if self.app.auth_state != "valid":
            self.app.toast_manager.show(
                "Advertencia",
                "No se pudo validar contra campus. Intentamos la busqueda igual (puede requerir PHPSESSID).",
                kind="warning",
            )

        self.search_button.configure(state="disabled", text="Buscando...")
        self._set_empty_state("Buscando materias...")

        def worker() -> None:
            try:
                results = search_campus_aulas(
                    self.app.auth_session,
                    query=query,
                    category=category,
                    progress=self._queue_status,
                )
                self.after(0, lambda: self._on_search_success(results))
            except Exception as exc:
                error_text = str(exc)
                self.after(0, lambda error_text=error_text: self._on_search_error(error_text))

        threading.Thread(target=worker, daemon=True).start()

    def _queue_status(self, text: str) -> None:
        self.after(0, lambda: self.app.toast_manager.show("Buscador", text, kind="info"))

    def _on_search_success(self, results) -> None:
        self.search_button.configure(state="normal", text="Buscar")
        self._render_results(results)
        self.app.toast_manager.show("Búsqueda lista", f"Se encontraron {len(results)} materias.", kind="success")

    def _on_search_error(self, error_text: str) -> None:
        self.search_button.configure(state="normal", text="Buscar")
        self._set_empty_state("No se pudo completar la búsqueda.")
        self.app.toast_manager.show("Error de búsqueda", error_text, kind="error")


class TutorialPage(ctk.CTkFrame):
    def __init__(self, parent: ctk.CTkFrame):
        super().__init__(parent, fg_color=DISCORD_BG)

        self.grid_columnconfigure(0, weight=1)
        card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        card.grid(row=0, column=0, sticky="nsew", padx=24, pady=24)
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text="Tutorial: Como obtener las cookies",
            font=ctk.CTkFont(family=FONT_FAMILY, size=30, weight="bold"),
            text_color=DISCORD_TEXT,
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(18, 8))

        text = (
            "Opcion 1 - Pegar cookie directa:\n"
            "1. Abri algun curso en el navegador con tu sesion iniciada.\n"
            "2. Presiona F12 y ve a la pestaña Application/Storage > Cookies.\n"
            "3. Copia las cookies principales en formato: nombre=valor; nombre2=valor2\n"
            "4. Pegalas en la app en la seccion Pegar cookie.\n\n"
            "Opcion 2 - Cargar cookies.txt:\n"
            "1. Instala la extension 'Get cookies.txt LOCALLY'.\n"
            "2. Exporta las cookies del dominio del campus/qoodle.\n"
            "3. Guarda el archivo cookies.txt.\n"
            "4. En la app elige Cargar cookies.txt y selecciona ese archivo.\n"
        )

        tutorial_box = ctk.CTkTextbox(card, height=250, activate_scrollbars=True)
        tutorial_box.configure(
            fg_color="#1B1D21",
            text_color=DISCORD_TEXT,
            border_color=TOAST_BORDER,
            border_width=1,
            corner_radius=12,
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
        )
        tutorial_box.grid(row=1, column=0, sticky="nsew", padx=18)
        tutorial_box.insert("1.0", text)
        tutorial_box.configure(state="disabled")

        ctk.CTkButton(
            card,
            text="Ver video en YouTube",
            fg_color=DISCORD_ACCENT,
            hover_color="#4752C4",
            command=lambda: webbrowser.open(YOUTUBE_COOKIES_VIDEO),
        ).grid(row=2, column=0, sticky="w", padx=18, pady=(12, 18))


class AboutPage(ctk.CTkFrame):
    def __init__(self, parent: ctk.CTkFrame):
        super().__init__(parent, fg_color=DISCORD_BG)

        self.grid_columnconfigure(0, weight=1)
        card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        card.grid(row=0, column=0, sticky="nsew", padx=24, pady=24)
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text="Acerca de esta app",
            font=ctk.CTkFont(family=FONT_FAMILY, size=28, weight="bold"),
            text_color=DISCORD_TEXT,
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(18, 8))

        desc = (
            "Descargador de Materias permite bajar automaticamente los PDFs de una materia, "
            "guardar links no-PDF y generar un .rar organizado por unidades.\n\n"
            "Soporta cookies pegadas y archivos cookies.txt en formato Netscape "
            "(Get cookies.txt LOCALLY).\n\n"
            "Objetivo: que cualquier persona abra el ejecutable, complete el formulario "
            "y lo use sin necesidad de terminal."
        )

        text = ctk.CTkTextbox(card, height=220)
        text.configure(
            fg_color="#1B1D21",
            text_color=DISCORD_TEXT,
            border_color=TOAST_BORDER,
            border_width=1,
            corner_radius=12,
            font=ctk.CTkFont(family=FONT_FAMILY, size=13),
        )
        text.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 18))
        card.grid_rowconfigure(1, weight=1)
        text.insert("1.0", desc)
        text.configure(state="disabled")


def run_gui() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    run_gui()
