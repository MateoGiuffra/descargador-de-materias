Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$pythonBase = (poetry run python -c "import sys; print(sys.base_prefix)").Trim()
$tclDir = Join-Path $pythonBase 'tcl\tcl8.6'
$tkDir = Join-Path $pythonBase 'tcl\tk8.6'

if (-not (Test-Path $tclDir) -or -not (Test-Path $tkDir)) {
    throw "No se encontraron Tcl/Tk en '$pythonBase'. Necesitas una instalacion de Python con soporte Tk para generar el exe."
}

$env:TCL_LIBRARY = $tclDir
$env:TK_LIBRARY = $tkDir

$exePath = Join-Path (Get-Location) 'dist\DescargadorMaterias.exe'
if (Test-Path $exePath) {
  try {
    Remove-Item $exePath -Force
  }
  catch {
    throw "No se puede sobrescribir '$exePath'. Cerrá el programa (y cualquier proceso DescargadorMaterias.exe) y volvé a ejecutar el build."
  }
}

Write-Host 'Generando ejecutable Windows...' -ForegroundColor Cyan
poetry run pyinstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name DescargadorMaterias `
  --add-data "assets;assets" `
  --hidden-import tkinter `
  --hidden-import tkinter.filedialog `
  --hidden-import _tkinter `
  --add-data "$tclDir;tcl/tcl8.6" `
  --add-data "$tkDir;tcl/tk8.6" `
  app_gui.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller terminó con código $LASTEXITCODE. Revisá la salida de arriba para el error exacto."
}

Write-Host 'Listo. Ejecutable en dist/DescargadorMaterias.exe' -ForegroundColor Green
