"""Catálogo de formatos y detección de familia por extensión.

Una "familia" agrupa archivos que se convierten con el mismo motor y que
comparten los mismos formatos de destino.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Target:
    """Formato de destino."""

    ext: str          # extensión final (ej. "jpg", "tar.gz")
    label: str        # nombre visible
    icon: str         # icono simbólico de GTK
    category: str     # grupo para la interfaz
    description: str = ""
    extract: bool = False  # acción especial: extraer comprimido


# --- Familias de origen ---------------------------------------------------

FAMILY_EXTENSIONS: dict[str, set[str]] = {
    "imagen": {
        "jpg", "jpeg", "png", "webp", "avif", "heic", "heif",
        "gif", "bmp", "tif", "tiff", "ico", "svg",
    },
    "pdf": {"pdf"},
    "md": {"md", "markdown"},
    "writer": {"doc", "docx", "odt", "rtf", "txt", "html", "htm"},
    "calc": {"csv", "xls", "xlsx", "ods"},
    "impress": {"ppt", "pptx", "odp"},
    "audio": {
        "mp3", "wav", "flac", "ogg", "oga", "opus", "m4a", "aac",
        "wma", "aiff", "aif", "alac",
    },
    "video": {
        "mp4", "mkv", "webm", "avi", "mov", "m4v", "wmv", "flv",
        "mpg", "mpeg", "3gp", "ts", "ogv",
    },
    "comprimido": {
        "zip", "tar", "gz", "tgz", "bz2", "xz", "rar", "7z", "zst",
    },
}

# Mapa extensión -> familia (la primera coincidencia gana)
EXT_TO_FAMILY: dict[str, str] = {}
for _familia, _exts in FAMILY_EXTENSIONS.items():
    for _ext in _exts:
        EXT_TO_FAMILY.setdefault(_ext, _familia)


# --- Formatos de destino por familia --------------------------------------

IMAGE_TARGETS = [
    Target("png", "PNG", "image-png", "Imagen"),
    Target("jpg", "JPG", "image-jpeg", "Imagen"),
    Target("webp", "WEBP", "image-x-generic", "Imagen"),
    Target("avif", "AVIF", "image-x-generic", "Imagen"),
    Target("gif", "GIF", "image-gif", "Imagen"),
    Target("bmp", "BMP", "image-x-generic", "Imagen"),
    Target("tiff", "TIFF", "image-x-generic", "Imagen"),
    Target("ico", "ICO", "image-x-generic", "Imagen"),
    Target("pdf", "PDF", "x-office-document", "Imagen"),
    Target(
        "sin_fondo",
        "Sin fondo (PNG)",
        "image-x-generic",
        "Imagen",
        "Quita el fondo con IA y guarda un PNG transparente",
    ),
]

PDF_TARGETS = [
    Target("png", "PNG", "image-png", "Documento"),
    Target("jpg", "JPG", "image-jpeg", "Documento"),
    Target("txt", "TXT", "text-x-generic", "Documento"),
]

MD_TARGETS = [
    Target("html", "HTML", "text-html", "Documento"),
    Target("pdf", "PDF", "x-office-document", "Documento"),
]

WRITER_TARGETS = [
    Target("pdf", "PDF", "x-office-document", "Documento"),
    Target("docx", "DOCX", "x-office-document", "Documento"),
    Target("odt", "ODT", "x-office-document", "Documento"),
    Target("rtf", "RTF", "x-office-document", "Documento"),
    Target("txt", "TXT", "text-x-generic", "Documento"),
    Target("html", "HTML", "text-html", "Documento"),
]

CALC_TARGETS = [
    Target("pdf", "PDF", "x-office-spreadsheet", "Documento"),
    Target("xlsx", "XLSX", "x-office-spreadsheet", "Documento"),
    Target("ods", "ODS", "x-office-spreadsheet", "Documento"),
    Target("csv", "CSV", "text-x-generic", "Documento"),
]

IMPRESS_TARGETS = [
    Target("pdf", "PDF", "x-office-presentation", "Documento"),
    Target("pptx", "PPTX", "x-office-presentation", "Documento"),
    Target("odp", "ODP", "x-office-presentation", "Documento"),
]

AUDIO_TARGETS = [
    Target("mp3", "MP3", "audio-x-generic", "Audio"),
    Target("wav", "WAV", "audio-x-generic", "Audio"),
    Target("flac", "FLAC", "audio-x-generic", "Audio"),
    Target("ogg", "OGG", "audio-x-generic", "Audio"),
    Target("opus", "OPUS", "audio-x-generic", "Audio"),
    Target("m4a", "M4A", "audio-x-generic", "Audio"),
    Target("aac", "AAC", "audio-x-generic", "Audio"),
]

VIDEO_TARGETS = [
    Target("mp4", "MP4", "video-x-generic", "Vídeo"),
    Target("mkv", "MKV", "video-x-generic", "Vídeo"),
    Target("webm", "WEBM", "video-x-generic", "Vídeo"),
    Target("mov", "MOV", "video-x-generic", "Vídeo"),
    Target("avi", "AVI", "video-x-generic", "Vídeo"),
    Target("gif", "GIF", "image-gif", "Vídeo"),
    Target("mp3", "MP3 (audio)", "audio-x-generic", "Vídeo"),
]

ARCHIVE_TARGETS = [
    Target("zip", "ZIP", "package-x-generic", "Comprimido"),
    Target("tar.gz", "TAR.GZ", "package-x-generic", "Comprimido"),
]

EXTRACT_TARGET = Target(
    "extraer",
    "Extraer aquí",
    "package-x-generic",
    "Comprimido",
    "Descomprime en una carpeta junto al archivo",
    extract=True,
)


TARGETS_BY_FAMILY: dict[str, list[Target]] = {
    "imagen": IMAGE_TARGETS,
    "pdf": PDF_TARGETS,
    "md": MD_TARGETS,
    "writer": WRITER_TARGETS,
    "calc": CALC_TARGETS,
    "impress": IMPRESS_TARGETS,
    "audio": AUDIO_TARGETS,
    "video": VIDEO_TARGETS,
    "comprimido": ARCHIVE_TARGETS + [EXTRACT_TARGET],
    "carpeta": list(ARCHIVE_TARGETS),
}


def family_of(path: str | Path) -> str:
    """Devuelve la familia del archivo o lanza ValueError si no se admite."""
    ruta = Path(path)
    if ruta.is_dir():
        return "carpeta"
    ext = ruta.suffix.lower().lstrip(".")
    # Casos especiales de doble extensión
    nombre = ruta.name.lower()
    if nombre.endswith(".tar.gz") or nombre.endswith(".tar.bz2") or nombre.endswith(".tar.xz"):
        return "comprimido"
    familia = EXT_TO_FAMILY.get(ext)
    if familia is None:
        raise ValueError(f"Formato no admitido: .{ext}" if ext else "Archivo sin extensión")
    return familia


def targets_for(path: str | Path) -> list[Target]:
    """Formatos de destino válidos para un archivo concreto."""
    return TARGETS_BY_FAMILY.get(family_of(path), [])


def compatible_targets(paths: list[str | Path]) -> list[Target]:
    """Formatos válidos para todos los archivos a la vez.

    ZIP y TAR.GZ se ofrecen siempre porque agrupan cualquier mezcla.
    """
    if not paths:
        return []

    rutas = [Path(p) for p in paths]
    if any(ruta.is_dir() for ruta in rutas):
        return list(ARCHIVE_TARGETS)

    listas = [targets_for(p) for p in rutas]
    if any(not lista for lista in listas):
        return list(ARCHIVE_TARGETS)

    comunes = {t.ext for t in listas[0]}
    for lista in listas[1:]:
        comunes &= {t.ext for t in lista}

    validos = [t for t in listas[0] if t.ext in comunes]
    existentes = {t.ext for t in validos}
    for target in ARCHIVE_TARGETS:
        if target.ext not in existentes:
            validos.append(target)
    return validos


def target_by_ext(ext: str, family: str | None = None) -> Target | None:
    """Busca un destino por extensión, opcionalmente dentro de una familia."""
    familias = [family] if family else list(TARGETS_BY_FAMILY)
    for fam in familias:
        for target in TARGETS_BY_FAMILY.get(fam, []):
            if target.ext == ext:
                return target
    return None


def all_targets() -> list[Target]:
    """Todos los destinos sin repetir extensión."""
    vistos: set[str] = set()
    resultado: list[Target] = []
    for lista in TARGETS_BY_FAMILY.values():
        for target in lista:
            clave = f"{target.category}:{target.ext}"
            if clave not in vistos:
                vistos.add(clave)
                resultado.append(target)
    return resultado
