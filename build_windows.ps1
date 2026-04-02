$ErrorActionPreference = "Stop"

Write-Host "Generando ejecutable Windows..." -ForegroundColor Cyan
poetry run pyinstaller --noconfirm --clean --onefile --windowed --name DescargadorMaterias app_gui.py

Write-Host "Listo. Ejecutable en dist/DescargadorMaterias.exe" -ForegroundColor Green
