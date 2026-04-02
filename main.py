from __future__ import annotations

import argparse
import sys

from downloader_core import DownloadOptions, run_download


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Descarga PDFs de una materia Moodle y arma un .rar organizado por unidades."
    )
    parser.add_argument("--materia", required=False, help="Nombre del archivo final sin extension. Ej: mate-2")
    parser.add_argument("--url", help="URL del curso en Moodle")
    parser.add_argument("--html-file", help="HTML del curso guardado localmente")
    parser.add_argument("--cookie", help="Header Cookie completo")
    parser.add_argument(
        "--cookie-file",
        help=(
            "Archivo con cookies. Puede ser una linea Cookie normal o "
            "el formato Netscape de la extension Get cookies.txt LOCALLY"
        ),
    )
    parser.add_argument(
        "--headers",
        help="Headers extra en formato 'Key: Value' por linea (opcional)",
    )
    parser.add_argument(
        "--headers-file",
        help="Archivo .txt con headers extra en formato 'Key: Value' por linea (opcional)",
    )
    parser.add_argument("--output-dir", default="data", help="Carpeta de salida (default: data)")
    parser.add_argument("--rar-path", help="Ruta manual al ejecutable rar (Rar.exe/rar)")
    parser.add_argument("--gui", action="store_true", help="Inicia la interfaz grafica")
    return parser.parse_args()


def cli_main() -> int:
    args = parse_args()

    if args.gui:
        from app_gui import run_gui

        run_gui()
        return 0

    if not args.materia:
        print("Falta --materia (o usa --gui)")
        return 2

    options = DownloadOptions(
        materia=args.materia,
        output_dir=args.output_dir,
        url=args.url,
        html_file=args.html_file,
        cookie_raw=args.cookie,
        cookie_file=args.cookie_file,
        headers_raw=args.headers,
        headers_file=args.headers_file,
        rar_path=args.rar_path,
    )

    try:
        result = run_download(options, progress=print)
    except Exception as exc:
        print(f"Error: {exc}")
        print(
            "Tip PowerShell: si usas --cookie directo, ponelo entre comillas simples. "
            "Si no, usa --cookie-file."
        )
        return 1

    print(f"Listo: {result.output_rar}")
    print(f"PDFs descargados: {result.downloaded_pdfs}")
    return 0


if __name__ == "__main__":
    sys.exit(cli_main())
    