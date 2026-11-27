"""Motores de conversión.

Cada familia delega en la herramienta adecuada:
- imagen  -> ImageMagick
- pdf     -> poppler (pdftoppm / pdftotext)
- oficina -> LibreOffice (headless)
- md      -> conversor propio + LibreOffice
- audio/vídeo -> ffmpeg
- comprimidos -> zipfile / tarfile / bsdtar
"""

from __future__ import annotations

import html
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path

from .formats import Target, family_of


class ConversionError(Exception):
    """Error de conversión con un mensaje legible."""


# --- Utilidades -----------------------------------------------------------

def _binario(*nombres: str) -> str:
    for nombre in nombres:
        ruta = shutil.which(nombre)
        if ruta:
            return ruta
    raise ConversionError(f"No se encontró ninguna de estas herramientas: {', '.join(nombres)}")


def _ejecutar(cmd: list[str], timeout: int = 3600) -> subprocess.CompletedProcess:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as exc:
        raise ConversionError(f"No se encontró el programa: {cmd[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise ConversionError("La conversión tardó demasiado y se canceló") from exc
    if proc.returncode != 0:
        detalle = (proc.stderr or proc.stdout or "").strip()
        lineas = [l for l in detalle.splitlines() if l.strip()]
        raise ConversionError(lineas[-1] if lineas else f"Falló: {' '.join(cmd)}")
    return proc


def _ruta_unica(directorio: Path, tallo: str, ext: str) -> Path:
    """Evita sobrescribir: nombre.ext, nombre (1).ext, nombre (2).ext..."""
    candidato = directorio / f"{tallo}.{ext}"
    numero = 1
    while candidato.exists():
        candidato = directorio / f"{tallo} ({numero}).{ext}"
        numero += 1
    return candidato


def _ruta_carpeta_unica(directorio: Path, tallo: str) -> Path:
    """Carpeta nueva sin pisar otra: nombre, nombre (1), nombre (2)..."""
    candidato = directorio / tallo
    numero = 1
    while candidato.exists():
        candidato = directorio / f"{tallo} ({numero})"
        numero += 1
    return candidato


def _mover_resultado(origen: Path, destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(origen), str(destino))
    return destino


# --- Imagen ---------------------------------------------------------------

# rembg vive en un entorno virtual del proyecto para no mezclar dependencias
# con el Python del sistema. El modelo se descarga una sola vez.
_PYTHON_REMBG = Path(__file__).resolve().parent.parent / ".venv/bin/python"
_SCRIPT_REMBG = Path(__file__).with_name("quitar_fondo.py")


def _quitar_fondo(origen: Path) -> list[Path]:
    """Elimina el fondo de una imagen con rembg y guarda un PNG con alfa."""
    if not _PYTHON_REMBG.exists():
        raise ConversionError(
            "Falta el entorno de «Quitar fondo». Ejecuta install.sh para prepararlo."
        )
    if not _SCRIPT_REMBG.exists():
        raise ConversionError("Falta el módulo quitar_fondo.py del proyecto")

    # rembg trabaja con PNG; ImageMagick normaliza cualquier formato de entrada
    # (incluidos SVG, HEIC o AVIF) antes de pasárselo.
    with tempfile.TemporaryDirectory(prefix="conversor-fondo-") as tmp:
        entrada = Path(tmp) / "entrada.png"
        _ejecutar([_binario("magick", "convert"), str(origen), str(entrada)])

        destino = _ruta_unica(origen.parent, origen.stem, "png")
        _ejecutar(
            [str(_PYTHON_REMBG), str(_SCRIPT_REMBG), str(entrada), str(destino)],
            timeout=900,
        )
        if not destino.exists():
            raise ConversionError("rembg no generó la imagen sin fondo")
    return [destino]


def _convertir_imagen(origen: Path, target: Target, calidad: int) -> list[Path]:
    if target.ext == "sin_fondo":
        return _quitar_fondo(origen)

    magick = _binario("magick", "convert")
    destino = _ruta_unica(origen.parent, origen.stem, target.ext)

    cmd = [magick, str(origen)]
    if target.ext in {"jpg", "jpeg"}:
        # JPEG no admite transparencia: se aplana sobre blanco
        cmd += ["-background", "white", "-alpha", "remove", "-alpha", "off"]
    if target.ext == "ico":
        cmd += ["-define", "icon:auto-resize=256,128,64,48,32,16"]
    if target.ext in {"jpg", "jpeg", "webp", "avif", "heic", "heif", "tiff"}:
        cmd += ["-quality", str(calidad)]
    cmd.append(str(destino))
    _ejecutar(cmd)
    return [destino]


# --- PDF ------------------------------------------------------------------

def _paginas_pdf(origen: Path) -> int:
    try:
        salida = _ejecutar([_binario("pdfinfo"), str(origen)], timeout=60).stdout
        for linea in salida.splitlines():
            if linea.lower().startswith("pages:"):
                return int(linea.split(":", 1)[1].strip())
    except (ConversionError, ValueError):
        pass
    return 1


def _convertir_pdf(origen: Path, target: Target, calidad: int) -> list[Path]:
    if target.ext == "txt":
        destino = _ruta_unica(origen.parent, origen.stem, "txt")
        _ejecutar([_binario("pdftotext"), "-layout", str(origen), str(destino)])
        return [destino]

    if target.ext not in {"png", "jpg", "jpeg"}:
        raise ConversionError(f"PDF a .{target.ext} no está soportado")

    pdftoppm = _binario("pdftoppm")
    with tempfile.TemporaryDirectory(prefix="conversor-pdf-") as tmp:
        prefijo = Path(tmp) / "pagina"
        cmd = [pdftoppm, "-r", "150"]
        if target.ext in {"jpg", "jpeg"}:
            cmd += ["-jpeg", "-jpegopt", f"quality={calidad}"]
        else:
            cmd += ["-png"]
        cmd += [str(origen), str(prefijo)]
        _ejecutar(cmd)

        generadas = sorted(Path(tmp).glob("pagina-*"))
        if not generadas:
            raise ConversionError("No se generó ninguna imagen del PDF")

        resultados: list[Path] = []
        paginas = len(generadas)
        for indice, imagen in enumerate(generadas, start=1):
            if paginas == 1:
                tallo = origen.stem
            else:
                tallo = f"{origen.stem}-{indice}"
            destino = _ruta_unica(origen.parent, tallo, target.ext)
            resultados.append(_mover_resultado(imagen, destino))
        return resultados


# --- Documentos de oficina (LibreOffice) ----------------------------------

_FILTROS_LO = {
    "pdf": "pdf",
    "docx": "docx:MS Word 2007 XML",
    "odt": "odt:writer8",
    "rtf": "rtf:Rich Text Format",
    "txt": "txt:Text",
    "html": "html:HTML (StarWriter)",
    "xlsx": "xlsx:Calc MS Excel 2007 XML",
    "ods": "ods:calc8",
    "csv": "csv:Text - txt - csv (StarCalc):44,34,76",
    "pptx": "pptx:Impress MS PowerPoint 2007 XML",
    "odp": "odp:impress8",
}


def _convertir_con_libreoffice(
    origen: Path,
    ext_destino: str,
    directorio_final: Path | None = None,
    tallo_final: str | None = None,
) -> Path:
    filtro = _FILTROS_LO.get(ext_destino)
    if filtro is None:
        raise ConversionError(f"LibreOffice no soporta la salida .{ext_destino}")

    with tempfile.TemporaryDirectory(prefix="conversor-lo-") as tmp:
        perfil = Path(tmp) / "perfil"
        salida = Path(tmp) / "salida"
        salida.mkdir()
        cmd = [
            _binario("libreoffice", "soffice"),
            f"-env:UserInstallation=file://{perfil}",
            "--headless",
            "--norestore",
            "--convert-to", filtro,
            "--outdir", str(salida),
            str(origen),
        ]
        _ejecutar(cmd, timeout=600)
        generados = [p for p in salida.iterdir() if p.is_file()]
        if not generados:
            raise ConversionError("LibreOffice no generó ningún archivo")
        producido = generados[0]
        directorio_final = directorio_final or origen.parent
        tallo_final = tallo_final or origen.stem
        destino = _ruta_unica(directorio_final, tallo_final, ext_destino)
        return _mover_resultado(producido, destino)


# --- Markdown -------------------------------------------------------------

def _markdown_a_html(texto: str) -> str:
    """Conversor Markdown mínimo (títulos, listas, código, énfasis, enlaces)."""
    lineas = texto.splitlines()
    salida: list[str] = []
    en_codigo = False
    en_lista = False

    def cerrar_lista() -> None:
        nonlocal en_lista
        if en_lista:
            salida.append("</ul>")
            en_lista = False

    def en_linea(fragmento: str) -> str:
        fragmento = html.escape(fragmento)
        fragmento = re.sub(r"`([^`]+)`", r"<code>\1</code>", fragmento)
        fragmento = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", fragmento)
        fragmento = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", fragmento)
        fragmento = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', fragmento)
        return fragmento

    for linea in lineas:
        if linea.strip().startswith("```"):
            cerrar_lista()
            if en_codigo:
                salida.append("</code></pre>")
            else:
                salida.append("<pre><code>")
            en_codigo = not en_codigo
            continue
        if en_codigo:
            salida.append(html.escape(linea))
            continue

        despojado = linea.strip()
        if not despojado:
            cerrar_lista()
            continue

        coincidencia = re.match(r"^(#{1,6})\s+(.*)$", despojado)
        if coincidencia:
            cerrar_lista()
            nivel = len(coincidencia.group(1))
            salida.append(f"<h{nivel}>{en_linea(coincidencia.group(2))}</h{nivel}>")
            continue

        if re.match(r"^[-*+]\s+", despojado):
            if not en_lista:
                salida.append("<ul>")
                en_lista = True
            salida.append(f"<li>{en_linea(re.sub(r'^[-*+]\\s+', '', despojado))}</li>")
            continue

        if despojado.startswith(">"):
            cerrar_lista()
            salida.append(f"<blockquote>{en_linea(despojado.lstrip('> '))}</blockquote>")
            continue

        if re.match(r"^(-{3,}|\*{3,})$", despojado):
            cerrar_lista()
            salida.append("<hr>")
            continue

        cerrar_lista()
        salida.append(f"<p>{en_linea(despojado)}</p>")

    cerrar_lista()
    cuerpo = "\n".join(salida)
    return (
        "<!DOCTYPE html><html lang=\"es\"><head><meta charset=\"utf-8\">"
        "<style>body{font-family:sans-serif;max-width:52em;margin:2em auto;"
        "line-height:1.6;padding:0 1em}code{background:#f2f2f2;padding:.1em .3em}"
        "pre{background:#f2f2f2;padding:1em;overflow:auto}</style></head>"
        f"<body>{cuerpo}</body></html>"
    )


def _convertir_markdown(origen: Path, target: Target, calidad: int) -> list[Path]:
    texto = origen.read_text(encoding="utf-8", errors="replace")
    documento = _markdown_a_html(texto)
    if target.ext == "html":
        destino = _ruta_unica(origen.parent, origen.stem, "html")
        destino.write_text(documento, encoding="utf-8")
        return [destino]
    if target.ext == "pdf":
        with tempfile.TemporaryDirectory(prefix="conversor-md-") as tmp:
            html_temporal = Path(tmp) / f"{origen.stem}.html"
            html_temporal.write_text(documento, encoding="utf-8")
            producido = _convertir_con_libreoffice(
                html_temporal, "pdf", origen.parent, origen.stem
            )
            return [producido]
    raise ConversionError(f"Markdown a .{target.ext} no está soportado")


# --- Audio y vídeo (ffmpeg) ----------------------------------------------

_AJUSTES_AUDIO = {
    "mp3": ["-c:a", "libmp3lame", "-q:a", "2"],
    "wav": ["-c:a", "pcm_s16le"],
    "flac": ["-c:a", "flac"],
    "ogg": ["-c:a", "libvorbis", "-q:a", "5"],
    "opus": ["-c:a", "libopus", "-b:a", "128k"],
    "m4a": ["-c:a", "aac", "-b:a", "192k"],
    "aac": ["-c:a", "aac", "-b:a", "192k"],
}

_AJUSTES_VIDEO = {
    "mp4": ["-c:v", "libx264", "-preset", "medium", "-crf", "23",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"],
    "mkv": ["-c:v", "libx264", "-preset", "medium", "-crf", "23",
            "-c:a", "aac", "-b:a", "160k"],
    "webm": ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0",
             "-c:a", "libopus", "-b:a", "128k"],
    "mov": ["-c:v", "libx264", "-preset", "medium", "-crf", "23",
            "-c:a", "aac", "-b:a", "160k"],
    "avi": ["-c:v", "mpeg4", "-q:v", "5", "-c:a", "libmp3lame"],
    "gif": ["-vf", "fps=12,scale=640:-1:flags=lanczos,"
                  "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse",
            "-loop", "0"],
}


def _tiene_audio(origen: Path) -> bool:
    """Comprueba si el archivo tiene alguna pista de audio."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return True
    try:
        proc = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=index", "-of", "csv=p=0", str(origen)],
            capture_output=True, text=True, timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return True
    return bool(proc.stdout.strip())


def _convertir_media(origen: Path, target: Target) -> list[Path]:
    ext = target.ext
    if ext in _AJUSTES_AUDIO and not _tiene_audio(origen):
        raise ConversionError("El archivo no tiene pista de audio")
    destino = _ruta_unica(origen.parent, origen.stem, ext)
    cmd = [_binario("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error",
           "-i", str(origen)]

    if ext in _AJUSTES_AUDIO:
        cmd += ["-vn"] + _AJUSTES_AUDIO[ext]
    elif ext in _AJUSTES_VIDEO:
        cmd += _AJUSTES_VIDEO[ext]
    elif ext == "mp3":
        cmd += ["-vn"] + _AJUSTES_AUDIO["mp3"]
    else:
        raise ConversionError(f"Formato de salida no soportado: .{ext}")

    cmd.append(str(destino))
    _ejecutar(cmd)
    return [destino]


# --- Comprimidos ----------------------------------------------------------

def _comprimir(origenes: list[Path], target: Target) -> list[Path]:
    if not origenes:
        raise ConversionError("No hay archivos que comprimir")

    primero = origenes[0]
    base = primero.stem if len(origenes) == 1 else (primero.parent.name or "archivo")
    directorio = primero.parent
    destino = _ruta_unica(directorio, base, target.ext)

    if target.ext == "zip":
        with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zf:
            for ruta in origenes:
                if ruta.is_dir():
                    for archivo in sorted(ruta.rglob("*")):
                        if archivo.is_file():
                            zf.write(archivo, archivo.relative_to(ruta.parent))
                elif ruta.is_file():
                    zf.write(ruta, ruta.name)
    elif target.ext == "tar.gz":
        with tarfile.open(destino, "w:gz") as tf:
            for ruta in origenes:
                tf.add(ruta, arcname=ruta.name)
    else:
        raise ConversionError(f"Formato de compresión no soportado: .{target.ext}")
    return [destino]


def _extraer(origen: Path) -> list[Path]:
    if not origen.is_file():
        raise ConversionError("Solo se pueden extraer archivos comprimidos")
    # Quita la extensión completa, también en dobles como .tar.gz
    tallo = origen.name
    for sufijo in (".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst", ".tgz"):
        if tallo.lower().endswith(sufijo):
            tallo = tallo[: -len(sufijo)]
            break
    else:
        tallo = origen.stem
    destino = _ruta_carpeta_unica(origen.parent, tallo)
    destino.mkdir(parents=True, exist_ok=False)

    # bsdtar (libarchive) entiende zip, tar, gz, bz2, xz, rar y 7z
    bsdtar = shutil.which("bsdtar")
    if bsdtar:
        _ejecutar([bsdtar, "-xf", str(origen), "-C", str(destino)])
    elif shutil.which("unrar") and origen.suffix.lower() == ".rar":
        _ejecutar(["unrar", "x", "-y", str(origen), str(destino) + "/"])
    else:
        raise ConversionError("Falta bsdtar para extraer este comprimido")
    return [destino]


# --- Punto de entrada -----------------------------------------------------

def convertir(origen: str | Path, target: Target, calidad: int = 90) -> list[Path]:
    """Convierte un archivo y devuelve las rutas generadas."""
    ruta = Path(origen).expanduser()
    if not ruta.exists():
        raise ConversionError(f"No existe: {ruta}")

    familia = family_of(ruta)

    if target.extract:
        return _extraer(ruta)

    if familia == "imagen":
        return _convertir_imagen(ruta, target, calidad)
    if familia == "pdf":
        return _convertir_pdf(ruta, target, calidad)
    if familia == "md":
        return _convertir_markdown(ruta, target, calidad)
    if familia in {"writer", "calc", "impress"}:
        return [_convertir_con_libreoffice(ruta, target.ext)]
    if familia == "audio":
        return _convertir_media(ruta, target)
    if familia == "video":
        return _convertir_media(ruta, target)
    if familia == "comprimido":
        if target.ext == "extraer":
            return _extraer(ruta)
        raise ConversionError("Para comprimir usa la acción de compresión con los archivos seleccionados")

    raise ConversionError(f"No hay motor para la familia «{familia}»")


def comprimir(origenes: list[str | Path], target: Target) -> list[Path]:
    """Comprime uno o varios archivos/carpetas en un único archivo."""
    rutas = [Path(p).expanduser().resolve() for p in origenes]
    return _comprimir(rutas, target)
