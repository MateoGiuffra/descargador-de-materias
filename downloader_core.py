from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

DEFAULT_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-AR,es;q=0.9,en;q=0.8",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Upgrade-Insecure-Requests": "1",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}

UNIT_REGEX = re.compile(r"\bunidad\s*([0-9]+)", re.IGNORECASE)
ProgressCallback = Callable[[str], None]


@dataclass
class Activity:
    title: str
    url: str
    section_folder: str


@dataclass
class DownloadOptions:
    materia: str
    output_dir: str
    url: str | None = None
    html_file: str | None = None
    cookie_raw: str | None = None
    cookie_file: str | None = None
    headers_raw: str | None = None
    headers_file: str | None = None
    rar_path: str | None = None


@dataclass
class DownloadResult:
    output_rar: Path
    downloaded_pdfs: int
    links_file: Path


def sanitize_filename(text: str, fallback: str = "archivo") -> str:
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "", ascii_text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().strip(".")
    return cleaned or fallback


def parse_netscape_cookie_file(content: str) -> str:
    cookies: list[str] = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        parts = line.split("\t")
        if len(parts) >= 7:
            name = parts[5].strip()
            value = parts[6].strip()
            if name:
                cookies.append(f"{name}={value}")

    return "; ".join(cookies)


def load_netscape_cookies_to_session(session: requests.Session, content: str) -> int:
    added = 0
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        parts = line.split("\t")
        if len(parts) < 7:
            continue

        domain, _, path, secure_flag, _, name, value = parts[:7]
        cookie = requests.cookies.create_cookie(
            name=name,
            value=value,
            domain=domain,
            path=path or "/",
            secure=(secure_flag.upper() == "TRUE"),
        )
        session.cookies.set_cookie(cookie)
        added += 1
    return added


def load_cookie_value(cookie_raw: str | None, cookie_file: str | None) -> str:
    if cookie_raw and cookie_raw.strip():
        return cookie_raw.strip()

    if cookie_file:
        content = Path(cookie_file).read_text(encoding="utf-8", errors="ignore").strip()
        if "Netscape HTTP Cookie File" in content or "\t" in content:
            parsed = parse_netscape_cookie_file(content)
            return parsed.strip()
        return content.strip()

    return ""


def apply_session_cookies(
    session: requests.Session,
    cookie_raw: str | None,
    cookie_file: str | None,
) -> int:
    if cookie_file:
        content = Path(cookie_file).read_text(encoding="utf-8", errors="ignore").strip()
        if "Netscape HTTP Cookie File" in content or "\t" in content:
            session.headers.pop("Cookie", None)
            return load_netscape_cookies_to_session(session, content)

        if content:
            session.headers["Cookie"] = content
            return 1
        return 0

    if cookie_raw and cookie_raw.strip():
        session.headers["Cookie"] = cookie_raw.strip()
        return 1

    return 0


def parse_headers_text(headers_text: str) -> dict[str, str]:
    headers: dict[str, str] = {}
    for raw_line in headers_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if key and value and key.lower() != "cookie":
            headers[key] = value
    return headers


def load_custom_headers(headers_raw: str | None, headers_file: str | None) -> dict[str, str]:
    if headers_raw and headers_raw.strip():
        return parse_headers_text(headers_raw)
    if headers_file:
        content = Path(headers_file).read_text(encoding="utf-8", errors="ignore")
        return parse_headers_text(content)
    return {}


def build_session(cookie_value: str, custom_headers: dict[str, str] | None = None) -> requests.Session:
    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)
    if custom_headers:
        session.headers.update(custom_headers)
    session.headers["Cookie"] = cookie_value
    return session


def fetch_course_html(
    *,
    session: requests.Session,
    url: str | None,
    html_file: str | None,
) -> tuple[str, str]:
    if html_file:
        html_path = Path(html_file)
        if not html_path.exists():
            raise FileNotFoundError(f"No existe el HTML local: {html_path}")
        return html_path.read_text(encoding="utf-8", errors="ignore"), html_path.name

    if not url:
        raise ValueError("Debes indicar url o html_file")

    response = session.get(url, timeout=30)
    response.raise_for_status()
    parsed = urlparse(url)
    basename = sanitize_filename(Path(parsed.path).name or "curso") + ".html"
    return response.text, basename


def detect_section_folder(section_title: str, intro_taken: bool) -> tuple[str, bool]:
    match = UNIT_REGEX.search(section_title or "")
    if match:
        return f"unidad-{match.group(1)}", intro_taken

    if not intro_taken:
        return "introduccion", True

    slug = sanitize_filename(section_title.lower().replace(" ", "-"), "extra")
    return f"extras/{slug}", intro_taken


def parse_course_activities(course_html: str, base_url: str | None) -> tuple[list[Activity], list[str]]:
    soup = BeautifulSoup(course_html, "html.parser")
    activities: list[Activity] = []
    direct_non_pdf_links: list[str] = []

    intro_taken = False
    for section in soup.select("li.section.main"):
        title_node = section.select_one("h3.sectionname span")
        section_title = title_node.get_text(" ", strip=True) if title_node else "Sin titulo"
        folder, intro_taken = detect_section_folder(section_title, intro_taken)

        for li in section.select("li.activity"):
            a = li.select_one("div.activityinstance a.aalink")
            if not a or not a.get("href"):
                continue

            raw_url = a["href"].strip()
            full_url = urljoin(base_url or "", raw_url)
            activity_title = a.get_text(" ", strip=True)
            activities.append(
                Activity(
                    title=sanitize_filename(activity_title, "recurso"),
                    url=full_url,
                    section_folder=folder,
                )
            )

    for a in soup.select("a[href]"):
        href = urljoin(base_url or "", a["href"].strip())
        if ".pdf" not in href.lower():
            direct_non_pdf_links.append(href)

    return activities, sorted(set(direct_non_pdf_links))


def detect_empty_activities_hint(course_html: str) -> str:
    lower_html = course_html.lower()
    if "login" in lower_html or "iniciar sesion" in lower_html or "acceso" in lower_html:
        return (
            "Parece que el servidor devolvio una pagina de login/acceso. "
            "Normalmente significa cookies vencidas o incompletas."
        )
    return "No se detectaron bloques de actividades en la pagina obtenida."


def extract_pdf_filename(response: requests.Response, default_name: str) -> str:
    disposition = response.headers.get("Content-Disposition", "")
    match = re.search(r"filename\*?=(?:UTF-8''|\")?([^\";]+)", disposition, flags=re.IGNORECASE)
    if match:
        return sanitize_filename(unquote(match.group(1)).strip(), default_name)

    path_name = Path(urlparse(response.url).path).name
    if path_name:
        return sanitize_filename(unquote(path_name), default_name)
    return default_name


def find_pdf_links_in_page(page_html: str, base_url: str) -> set[str]:
    soup = BeautifulSoup(page_html, "html.parser")
    found: set[str] = set()
    for a in soup.select("a[href]"):
        href = urljoin(base_url, a["href"].strip())
        lower = href.lower()
        if ".pdf" in lower or "pluginfile.php" in lower:
            found.add(href)
    return found


def download_pdfs(
    *,
    session: requests.Session,
    activities: list[Activity],
    root_dir: Path,
    progress: ProgressCallback | None = None,
) -> tuple[int, list[str]]:
    downloaded = 0
    other_links: set[str] = set()
    seen_pdf_urls: set[str] = set()

    for index, activity in enumerate(activities, start=1):
        if progress:
            progress(f"[{index}/{len(activities)}] Analizando: {activity.title}")

        try:
            page_resp = session.get(
                activity.url,
                timeout=30,
                allow_redirects=True,
                headers={"Referer": activity.url},
            )
        except requests.RequestException:
            other_links.add(activity.url)
            continue

        if page_resp.status_code >= 400:
            other_links.add(activity.url)
            continue

        content_type = page_resp.headers.get("Content-Type", "").lower()
        page_url = page_resp.url
        section_dir = root_dir / activity.section_folder
        section_dir.mkdir(parents=True, exist_ok=True)

        candidate_pdfs: set[str] = set()
        if "application/pdf" in content_type or page_url.lower().endswith(".pdf"):
            candidate_pdfs.add(page_url)
        else:
            candidate_pdfs.update(find_pdf_links_in_page(page_resp.text, page_url))

        if not candidate_pdfs:
            other_links.add(page_url)
            continue

        for pdf_url in candidate_pdfs:
            if pdf_url in seen_pdf_urls:
                continue
            seen_pdf_urls.add(pdf_url)

            try:
                pdf_resp = session.get(
                    pdf_url,
                    timeout=60,
                    allow_redirects=True,
                    headers={"Referer": page_url},
                )
                pdf_resp.raise_for_status()
            except requests.RequestException:
                other_links.add(pdf_url)
                continue

            header_content_type = pdf_resp.headers.get("Content-Type", "").lower()
            if "application/pdf" not in header_content_type and ".pdf" not in pdf_resp.url.lower():
                other_links.add(pdf_resp.url)
                continue

            fallback_name = sanitize_filename(activity.title, "recurso") + ".pdf"
            file_name = extract_pdf_filename(pdf_resp, fallback_name)
            if not file_name.lower().endswith(".pdf"):
                file_name += ".pdf"

            target = section_dir / file_name
            counter = 2
            while target.exists():
                target = section_dir / f"{Path(file_name).stem}_{counter}.pdf"
                counter += 1

            target.write_bytes(pdf_resp.content)
            downloaded += 1

    return downloaded, sorted(other_links)


def resolve_rar_executable(custom_rar_path: str | None = None) -> str | None:
    if custom_rar_path:
        candidate = Path(custom_rar_path)
        if candidate.exists() and candidate.is_file():
            return str(candidate)

    command = shutil.which("rar")
    if command:
        return command

    windows_candidates = [
        Path("C:/Program Files/WinRAR/Rar.exe"),
        Path("C:/Program Files (x86)/WinRAR/Rar.exe"),
    ]
    for candidate in windows_candidates:
        if candidate.exists():
            return str(candidate)

    return None


def build_rar(input_dir: Path, output_rar: Path, rar_path: str | None = None) -> None:
    rar_exe = resolve_rar_executable(rar_path)
    if not rar_exe:
        raise RuntimeError(
            "No se encontro el ejecutable 'rar'. Selecciona la ruta manualmente o instala WinRAR/rar."
        )

    output_rar.parent.mkdir(parents=True, exist_ok=True)
    if output_rar.exists():
        output_rar.unlink()

    command = [rar_exe, "a", "-r", "-ep1", str(output_rar), "."]
    result = subprocess.run(command, capture_output=True, text=True, shell=False, cwd=str(input_dir))
    if result.returncode != 0:
        raise RuntimeError(
            "No se pudo crear el RAR.\n"
            f"STDOUT: {result.stdout}\nSTDERR: {result.stderr}"
        )


def write_links_file(output_dir: Path, links: list[str]) -> Path:
    output_path = output_dir / "links-no-pdf.txt"
    content = "\n".join(sorted(set(links))) + "\n"
    output_path.write_text(content, encoding="utf-8")
    return output_path


def run_download(options: DownloadOptions, progress: ProgressCallback | None = None) -> DownloadResult:
    if progress:
        progress("Validando parametros...")

    materia_name = sanitize_filename(options.materia, "materia")
    if not materia_name:
        raise ValueError("El nombre de la materia no puede estar vacio")

    cookie_value = load_cookie_value(options.cookie_raw, options.cookie_file)
    if not cookie_value:
        raise ValueError("Faltan cookies. Debes pegar cookies o cargar un cookies.txt valido")

    custom_headers = load_custom_headers(options.headers_raw, options.headers_file)

    output_dir = Path(options.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    if progress:
        progress("Iniciando sesion y obteniendo HTML del curso...")

    session = build_session(cookie_value, custom_headers)
    cookies_loaded = apply_session_cookies(session, options.cookie_raw, options.cookie_file)
    if cookies_loaded <= 0:
        raise ValueError("No se pudieron aplicar cookies validas a la sesion")
    if progress and options.cookie_file:
        progress(f"Cookies aplicadas desde archivo: {cookies_loaded}")
    course_html, source_html_name = fetch_course_html(
        session=session,
        url=options.url,
        html_file=options.html_file,
    )

    activities, non_pdf_links_from_main = parse_course_activities(course_html, options.url)
    if not activities:
        hint = detect_empty_activities_hint(course_html)
        raise RuntimeError(
            "No se encontraron actividades en el curso. "
            f"Detalle: {hint}"
        )

    if progress:
        progress(f"Actividades detectadas: {len(activities)}")

    with tempfile.TemporaryDirectory(prefix=f"{materia_name}-") as tmp:
        root_dir = Path(tmp)
        html_dir = root_dir / "html"
        html_dir.mkdir(parents=True, exist_ok=True)
        html_output = html_dir / sanitize_filename(source_html_name, "curso.html")
        html_output.write_text(course_html, encoding="utf-8")

        downloaded_count, non_pdf_links_from_activities = download_pdfs(
            session=session,
            activities=activities,
            root_dir=root_dir,
            progress=progress,
        )

        links_file = write_links_file(
            root_dir,
            non_pdf_links_from_main + non_pdf_links_from_activities,
        )

        output_rar = output_dir / f"{materia_name}.rar"
        if progress:
            progress("Creando archivo RAR final...")
        build_rar(root_dir, output_rar, options.rar_path)

    if progress:
        progress(f"Proceso finalizado. PDFs descargados: {downloaded_count}")

    return DownloadResult(
        output_rar=output_rar,
        downloaded_pdfs=downloaded_count,
        links_file=links_file,
    )
