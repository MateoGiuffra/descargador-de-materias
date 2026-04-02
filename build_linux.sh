#!/usr/bin/env bash
set -euo pipefail

echo "Generando binario Linux..."
poetry run pyinstaller --noconfirm --clean --onefile --windowed --name descargador-materias app_gui.py

echo "Listo. Ejecutable en dist/descargador-materias"
