# Descargador de Materias

Aplicacion de escritorio (interfaz oscura estilo Discord) para descargar recursos de materias Moodle/Qoodle y generar un `.rar` organizado por unidades.

Tambien incluye modo CLI para automatizar.

## Lo que hace

- Formulario GUI para:
	- Link de la materia
	- Nombre de la materia (nombre final del `.rar`)
	- Carpeta de salida
	- Ruta manual de `rar` (si no esta en PATH)
- Cookies en 2 formatos:
	- Pegar cookie directa (`nombre=valor; nombre2=valor2`)
	- Cargar `cookies.txt` formato Netscape (`Get cookies.txt LOCALLY`)
- Tutorial dentro de la app con explicacion y boton a video de YouTube
- Soporte para headers HTTP extra (cuando el campus protege `pluginfile.php` con checks de navegador)
- Descarga PDFs y organiza por carpetas:
	- `unidad-N`
	- primera seccion no-unidad => `introduccion`
	- otras secciones no-unidad => `extras/...`
- Guarda links no-PDF en `links-no-pdf.txt`
- Guarda HTML principal
- Empaqueta todo como `data/<materia>.rar`

## Requisitos

- Python 3.13+
- Poetry
- `rar` instalado (WinRAR en Windows, `rar` en Linux) o ruta manual al ejecutable desde la app

## Instalacion

```bash
poetry install
```

## Ejecutar app GUI

```bash
poetry run python app_gui.py
```

Tambien puedes abrir la GUI con:

```bash
poetry run python main.py --gui
```

## Ejecutar modo CLI

```bash
poetry run python main.py \
	--materia mate-2 \
	--url "https://qoodle.uvq.edu.ar/course/view.php?id=31915" \
	--cookie-file cookies.txt
```

### Parametros CLI

- `--materia`: nombre del `.rar` final (sin extension)
- `--url`: URL del curso
- `--html-file`: HTML local del curso (opcional)
- `--cookie`: cookie directa (una sola cadena)
- `--cookie-file`: archivo de cookies (acepta Netscape cookies.txt)
- `--output-dir`: carpeta de salida (default `data`)
- `--headers`: headers extra en formato `Key: Value` por linea
- `--headers-file`: archivo `.txt` con headers extra
- `--rar-path`: ruta manual al ejecutable `rar`
- `--gui`: abre la app grafica

Ejemplo de headers extra:

```text
Referer: https://qoodle.uvq.edu.ar/course/view.php?id=31915
Origin: https://qoodle.uvq.edu.ar
Sec-Fetch-Site: same-origin
```

## PowerShell: detalle importante

En PowerShell, `;` separa comandos. Si usas `--cookie` directo, ponelo entre comillas simples.

Correcto:

```powershell
poetry run python main.py --materia mate-2 --url "https://qoodle.uvq.edu.ar/course/view.php?id=31915" --cookie 'MDL_SSP_SessID=...; MDL_SSP_AuthToken=...'
```

Recomendado: usar `--cookie-file`.

## Estructura generada dentro del .rar

```text
introduccion/
unidad-1/
unidad-2/
...
extras/
html/
links-no-pdf.txt
```

## Build ejecutable Windows (.exe)

```powershell
poetry run pyinstaller --noconfirm --onefile --windowed --name DescargadorMaterias app_gui.py
```

O con script:

```powershell
./build_windows.ps1
```

Salida:

- `dist/DescargadorMaterias.exe`

## Build ejecutable Linux

En Linux, compila desde Linux:

```bash
poetry run pyinstaller --noconfirm --onefile --windowed --name descargador-materias app_gui.py
```

O con script:

```bash
chmod +x build_linux.sh
./build_linux.sh
```

Salida:

- `dist/descargador-materias`

## Solucion de problemas

- `No se encontraron actividades...`
	- Las cookies pueden estar vencidas o incompletas.
	- Verifica que el link sea el curso real y que tu sesion siga abierta.

- `No se encontro el ejecutable 'rar'...`
	- Instala WinRAR/rar o selecciona la ruta manual en la app.

- `Faltan cookies...`
	- Pega cookie directa o carga `cookies.txt`.

