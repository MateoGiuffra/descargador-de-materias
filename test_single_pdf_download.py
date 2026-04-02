from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import requests

RESOURCE_URL = "https://qoodle.uvq.edu.ar/mod/resource/view.php?id=1543633"
DEFAULT_COOKIE = (
    "MDL_SSP_SessID=09674fbeae95d62a66613298ebc74604; "
    "MDL_SSP_AuthToken=_f3becbefaeebd0fab9e8aac69c32161ce13d08bd06; "
    "MoodleSessionQoodle=na9p53a1am54rcl445aak3hv7a; "
    "MOODLEID1_Qoodle=%25030%2591%2526%25D9%25AC%25BF%250F%25ABih%2583%253C%2525%25DD%2511%2500%25B8%25B0"
)

BASE_HEADERS = {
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Testea la descarga de un PDF desde mod/resource/view.php con redirects."
    )
    parser.add_argument(
        "--resource-url",
        default=RESOURCE_URL,
        help="URL mod/resource a testear (default: id=1543633)",
    )
    parser.add_argument(
        "--cookie",
        default=DEFAULT_COOKIE,
        help="Cookie completa en una sola cadena: a=b; c=d; ...",
    )
    parser.add_argument(
        "--cookie-file",
        help="Archivo cookies.txt en formato Netscape (recomendado para SSO)",
    )
    parser.add_argument(
        "--output",
        default="data/test-matrices.pdf",
        help="Ruta del PDF de salida (default: data/test-matrices.pdf)",
    )
    return parser.parse_args()


def load_netscape_cookies(session: requests.Session, file_path: str) -> int:
    content = Path(file_path).read_text(encoding="utf-8", errors="ignore")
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


def print_history(response: requests.Response) -> None:
    print("\n=== Redirect chain ===")
    if not response.history:
        print("Sin redirects")
        return

    for i, hop in enumerate(response.history, start=1):
        print(f"{i}. {hop.status_code} {hop.request.method} {hop.url}")
        location = hop.headers.get("Location", "")
        if location:
            print(f"   Location: {location}")


def is_pdf_response(response: requests.Response) -> bool:
    final_path = urlparse(response.url).path.lower()
    final_url_is_pdf = final_path.endswith(".pdf") or "/pluginfile.php/" in final_path
    content_is_pdf = "application/pdf" in response.headers.get("Content-Type", "").lower()
    return response.ok and (content_is_pdf or final_url_is_pdf)


def try_relay_state_pdf(session: requests.Session, final_login_url: str) -> requests.Response | None:
    parsed = urlparse(final_login_url)
    query = parse_qs(parsed.query)

    relay_values = query.get("RelayState")
    if not relay_values:
        return None

    relay_state = unquote(relay_values[0])
    if "pluginfile.php" not in relay_state and not relay_state.lower().endswith(".pdf"):
        return None

    print("\nIntentando RelayState directo...")
    print(f"RelayState: {relay_state}")

    try:
        relay_resp = session.get(
            relay_state,
            allow_redirects=True,
            timeout=60,
            headers={"Referer": final_login_url},
        )
        print(f"RelayState status: {relay_resp.status_code}")
        print(f"RelayState URL final: {relay_resp.url}")
        print(f"RelayState content-type: {relay_resp.headers.get('Content-Type', '')}")
        return relay_resp
    except requests.RequestException as exc:
        print(f"Error al pedir RelayState: {exc}")
        return None


def main() -> int:
    args = parse_args()

    session = requests.Session()
    session.headers.update(BASE_HEADERS)
    if args.cookie_file:
        count = load_netscape_cookies(session, args.cookie_file)
        print(f"Cookies cargadas desde archivo: {count}")
    else:
        session.headers["Cookie"] = args.cookie.strip()

    try:
        print(f"Solicitando recurso: {args.resource_url}")
        response = session.get(
            args.resource_url,
            allow_redirects=True,
            timeout=60,
            headers={"Referer": args.resource_url},
        )

        print_history(response)

        print("\n=== Final response ===")
        print(f"URL final: {response.url}")
        print(f"Status: {response.status_code}")
        print(f"Content-Type: {response.headers.get('Content-Type', '')}")
        print(f"Content-Length: {response.headers.get('Content-Length', '')}")

        if not is_pdf_response(response):
            if "loginuserpass.php" in response.url.lower() or "simplesaml" in response.url.lower():
                relay_response = try_relay_state_pdf(session, response.url)
                if relay_response is not None:
                    response = relay_response

        if not is_pdf_response(response):
            print("\nNo se obtuvo un PDF valido.")
            if "simplesaml" in response.url.lower() or "login" in response.url.lower():
                print("Detectado redirect a login SSO.")
                print(
                    "Si en navegador funciona pero aqui no, suele faltar cookie de acceso.uvq.edu.ar "
                    "(sesion SSO) en esta peticion."
                )
            preview = response.text[:500].replace("\n", " ") if response.text else ""
            print(f"Preview body: {preview}")
            return 1

        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(response.content)

        print(f"\nPDF guardado en: {out_path}")
        print(f"Bytes guardados: {len(response.content)}")
        return 0

    except requests.RequestException as exc:
        print(f"Error HTTP: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
