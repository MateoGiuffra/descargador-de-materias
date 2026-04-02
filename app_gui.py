from __future__ import annotations

import os
import sys
import threading
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox

def _configure_tcl_tk_env() -> None:
    # If the variables are already configured and valid, keep them.
    tcl_env = os.environ.get("TCL_LIBRARY")
    tk_env = os.environ.get("TK_LIBRARY")
    if tcl_env and tk_env and Path(tcl_env).exists() and Path(tk_env).exists():
        return

    candidates: list[Path] = []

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

from downloader_core import DownloadOptions, run_download

DISCORD_BG = "#1E1F22"
DISCORD_PANEL = "#2B2D31"
DISCORD_CARD = "#313338"
DISCORD_ACCENT = "#5865F2"
DISCORD_TEXT = "#F2F3F5"
DISCORD_SUBTEXT = "#B5BAC1"

YOUTUBE_COOKIES_VIDEO = "https://www.youtube.com/results?search_query=get+cookies.txt+locally+extension"


class App(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        self.title("Descargador de Materias")
        self.geometry("1180x760")
        self.minsize(1060, 700)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.configure(fg_color=DISCORD_BG)

        self._build_layout()
        self._build_sidebar()
        self._build_pages()
        self.show_page("form")

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color="#111214")
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        self.content = ctk.CTkFrame(self, corner_radius=0, fg_color=DISCORD_BG)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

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

        self.btn_tutorial = ctk.CTkButton(
            self.sidebar,
            text="Tutorial Cookies",
            command=lambda: self.show_page("tutorial"),
            fg_color=DISCORD_CARD,
            hover_color="#3D4148",
            anchor="w",
            height=42,
        )
        self.btn_tutorial.pack(fill="x", padx=16, pady=6)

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

    def _build_pages(self) -> None:
        self.pages["form"] = FormPage(self.content, self.show_page)
        self.pages["tutorial"] = TutorialPage(self.content)
        self.pages["about"] = AboutPage(self.content)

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


class FormPage(ctk.CTkScrollableFrame):
    def __init__(self, parent: ctk.CTkFrame, show_page_callback):
        super().__init__(parent, fg_color=DISCORD_BG)

        self.show_page_callback = show_page_callback
        self.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            self,
            text="Formulario de Descarga",
            font=ctk.CTkFont(size=30, weight="bold"),
            text_color=DISCORD_TEXT,
        )
        self.title_label.grid(row=0, column=0, sticky="w", padx=24, pady=(24, 8))

        self.subtitle_label = ctk.CTkLabel(
            self,
            text="Completa los campos y ejecuta. La app arma el .rar automaticamente.",
            font=ctk.CTkFont(size=14),
            text_color=DISCORD_SUBTEXT,
        )
        self.subtitle_label.grid(row=1, column=0, sticky="w", padx=24, pady=(0, 16))

        self.form_card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        self.form_card.grid(row=2, column=0, sticky="nsew", padx=24, pady=(0, 12))
        self.form_card.grid_columnconfigure(0, weight=1)

        self._build_form()

        self.log_card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        self.log_card.grid(row=3, column=0, sticky="nsew", padx=24, pady=(0, 24))
        self.log_card.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        self._build_log()

    def _field_label(self, text: str, row: int) -> None:
        lbl = ctk.CTkLabel(self.form_card, text=text, text_color=DISCORD_TEXT, font=ctk.CTkFont(size=14, weight="bold"))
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
        self._field_label("Cookies", row)
        row += 1

        self.cookie_mode = ctk.StringVar(value="paste")
        mode_row = ctk.CTkFrame(self.form_card, fg_color="transparent")
        mode_row.grid(row=row, column=0, sticky="ew", padx=18)
        mode_row.grid_columnconfigure(0, weight=1)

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
            text="Como saco las cookies?",
            command=lambda: self.show_page_callback("tutorial"),
            fg_color="transparent",
            text_color="#8EA1FF",
            hover_color="#2A2D31",
        ).grid(row=0, column=1, sticky="e")

        row += 1
        self.cookie_paste_box = ctk.CTkTextbox(self.form_card, height=90)
        self.cookie_paste_box.grid(row=row, column=0, sticky="ew", padx=18)

        self.cookie_file_row = ctk.CTkFrame(self.form_card, fg_color="transparent")
        self.cookie_file_row.grid(row=row, column=0, sticky="ew", padx=18)
        self.cookie_file_row.grid_columnconfigure(0, weight=1)
        self.cookie_file_entry = ctk.CTkEntry(self.cookie_file_row, placeholder_text="cookies.txt", height=36)
        self.cookie_file_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(self.cookie_file_row, text="Elegir archivo", width=120, command=self._pick_cookie_file).grid(row=0, column=1)
        self.cookie_file_row.grid_remove()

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
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        self.log_card.grid_rowconfigure(1, weight=1)
        self.log("App lista. Completa los datos y presiona Iniciar descarga.")

    def _on_cookie_mode_change(self, value: str) -> None:
        if value == "Pegar cookie":
            self.cookie_file_row.grid_remove()
            self.cookie_paste_box.grid()
        else:
            self.cookie_paste_box.grid_remove()
            self.cookie_file_row.grid()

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

    def _pick_cookie_file(self) -> None:
        selected = filedialog.askopenfilename(
            title="Elegir cookies.txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if selected:
            self.cookie_file_entry.delete(0, "end")
            self.cookie_file_entry.insert(0, selected)

    def log(self, text: str) -> None:
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    def _start_download(self) -> None:
        url = self.url_entry.get().strip()
        materia = self.materia_entry.get().strip()
        output_dir = self.output_entry.get().strip()
        rar_path = self.rar_entry.get().strip() or None

        if not url:
            messagebox.showerror("Falta el link", "Debes ingresar el link de la materia")
            return

        if not materia:
            messagebox.showerror("Falta el nombre", "Debes ingresar el nombre de la materia")
            return

        if not output_dir:
            messagebox.showerror("Falta carpeta", "Debes seleccionar una carpeta de salida")
            return

        if self.cookie_segment.get() == "Pegar cookie":
            cookie_raw = self.cookie_paste_box.get("1.0", "end").strip()
            cookie_file = None
            if not cookie_raw:
                messagebox.showerror("Faltan cookies", "Pega el contenido de la cookie")
                return
        else:
            cookie_file = self.cookie_file_entry.get().strip()
            cookie_raw = None
            if not cookie_file:
                messagebox.showerror("Faltan cookies", "Selecciona un cookies.txt")
                return

        headers_raw = self.headers_box.get("1.0", "end").strip() or None

        options = DownloadOptions(
            materia=materia,
            output_dir=output_dir,
            url=url,
            cookie_raw=cookie_raw,
            cookie_file=cookie_file,
            headers_raw=headers_raw,
            rar_path=rar_path,
        )

        self.start_button.configure(state="disabled", text="Procesando...")
        self.progress.configure(mode="indeterminate")
        self.progress.start()
        self.log("Iniciando proceso...")

        thread = threading.Thread(target=self._run_download_thread, args=(options,), daemon=True)
        thread.start()

    def _run_download_thread(self, options: DownloadOptions) -> None:
        try:
            result = run_download(options, progress=self._queue_log)
            self.after(0, lambda: self._on_download_success(result.output_rar, result.downloaded_pdfs))
        except Exception as exc:
            self.after(0, lambda: self._on_download_error(str(exc)))

    def _queue_log(self, text: str) -> None:
        self.after(0, lambda: self.log(text))

    def _on_download_success(self, output_rar: Path, count: int) -> None:
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(1)
        self.start_button.configure(state="normal", text="Iniciar descarga")
        self.log(f"Listo. Archivo generado: {output_rar}")
        self.log(f"PDFs descargados: {count}")
        messagebox.showinfo("Completado", f"Proceso finalizado.\nRAR: {output_rar}")

    def _on_download_error(self, error_text: str) -> None:
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(0)
        self.start_button.configure(state="normal", text="Iniciar descarga")
        self.log(f"Error: {error_text}")
        messagebox.showerror("Error", error_text)


class TutorialPage(ctk.CTkScrollableFrame):
    def __init__(self, parent: ctk.CTkFrame):
        super().__init__(parent, fg_color=DISCORD_BG)

        self.grid_columnconfigure(0, weight=1)
        card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        card.grid(row=0, column=0, sticky="nsew", padx=24, pady=24)
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            card,
            text="Tutorial: Como obtener las cookies",
            font=ctk.CTkFont(size=30, weight="bold"),
            text_color=DISCORD_TEXT,
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(18, 8))

        text = (
            "Opcion 1 - Pegar cookie directa:\n"
            "1. Abre el curso en el navegador con tu sesion iniciada.\n"
            "2. Presiona F12 y ve a la pestaña Application/Storage > Cookies.\n"
            "3. Copia las cookies principales en formato: nombre=valor; nombre2=valor2\n"
            "4. Pegalas en la app en la seccion Pegar cookie.\n\n"
            "Opcion 2 - Cargar cookies.txt:\n"
            "1. Instala la extension 'Get cookies.txt LOCALLY'.\n"
            "2. Exporta las cookies del dominio del campus/qoodle.\n"
            "3. Guarda el archivo cookies.txt.\n"
            "4. En la app elige Cargar cookies.txt y selecciona ese archivo.\n"
        )

        ctk.CTkTextbox(card, height=250, activate_scrollbars=True).grid(row=1, column=0, sticky="nsew", padx=18)
        explanation = card.winfo_children()[-1]
        explanation.insert("1.0", text)
        explanation.configure(state="disabled")

        ctk.CTkButton(
            card,
            text="Ver video en YouTube",
            fg_color=DISCORD_ACCENT,
            hover_color="#4752C4",
            command=lambda: webbrowser.open(YOUTUBE_COOKIES_VIDEO),
        ).grid(row=2, column=0, sticky="w", padx=18, pady=(12, 18))


class AboutPage(ctk.CTkScrollableFrame):
    def __init__(self, parent: ctk.CTkFrame):
        super().__init__(parent, fg_color=DISCORD_BG)

        card = ctk.CTkFrame(self, fg_color=DISCORD_PANEL, corner_radius=14)
        card.pack(fill="both", expand=True, padx=24, pady=24)

        ctk.CTkLabel(
            card,
            text="Acerca de esta app",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color=DISCORD_TEXT,
        ).pack(anchor="w", padx=18, pady=(18, 8))

        desc = (
            "Descargador de Materias permite bajar automaticamente los PDFs de una materia, "
            "guardar links no-PDF y generar un .rar organizado por unidades.\n\n"
            "Soporta cookies pegadas y archivos cookies.txt en formato Netscape "
            "(Get cookies.txt LOCALLY).\n\n"
            "Objetivo: que cualquier persona abra el ejecutable, complete el formulario "
            "y lo use sin necesidad de terminal."
        )

        text = ctk.CTkTextbox(card, height=220)
        text.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        text.insert("1.0", desc)
        text.configure(state="disabled")


def run_gui() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    run_gui()
