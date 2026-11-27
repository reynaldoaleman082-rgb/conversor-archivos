"""Genera los menús «Convertir con Conversor» de Dolphin (KDE).

Se instalan en ~/.local/share/kio/servicemenus/. Cada archivo se limita a los
tipos MIME de su familia, pero todos comparten el mismo X-KDE-Submenu, así que
KDE los fusiona en UNA sola entrada con un mini menú de formatos.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from . import formats

DESTINO = Path.home() / ".local/share/kio/servicemenus"

NOMBRE_APP = "Conversor"
SUBMENU = f"Convertir con {NOMBRE_APP}"


ABRIR_TARGET = formats.Target(
    "abrir",
    "Abrir Conversor…",
    "converter",
    "Conversor",
)


def _ejecutable() -> str:
    ruta = shutil.which("conversor-cli")
    if ruta:
        return ruta
    return str(Path.home() / ".local/bin/conversor-cli")


def _interfaz() -> str:
    ruta = shutil.which("conversor")
    if ruta:
        return ruta
    return str(Path.home() / ".local/bin/conversor")


def _nombre_accion(target: formats.Target) -> str:
    """Los nombres llevan la categoría para que el menú se explique solo."""
    if target.ext == "abrir" or target.extract:
        return target.label
    return f"{target.category} · {target.label}"


def _comando(target: formats.Target) -> str:
    if target.ext == "abrir":
        return f"{_interfaz()} %F"
    if target.extract:
        return f"{_ejecutable()} --extraer %F"
    return f"{_ejecutable()} --to {target.ext} %F"


def _acciones(targets: list[formats.Target], prefijo: str) -> tuple[str, str]:
    """Devuelve (lista de Actions, bloques de cada acción).

    KDE ordena el submenú por clave, así que el prefijo controla el orden:
    00 = abrir interfaz, 10/20/30/40 = formatos, t = comprimir, z = extraer.
    """
    nombres: list[str] = []
    bloques: list[str] = []
    for indice, target in enumerate(targets, start=1):
        sufijo = "".join(c for c in target.ext if c.isalnum())
        clave = f"{prefijo}{indice:02d}{sufijo}"
        nombres.append(clave)
        bloques.append(
            f"[Desktop Action {clave}]\n"
            f"Name={_nombre_accion(target)}\n"
            f"Icon={target.icon}\n"
            f"Exec={_comando(target)}\n"
        )
    return ";".join(nombres) + ";", "\n".join(bloques)


def _servicio(nombre: str, mime: str, targets: list[formats.Target],
              prefijo: str = "10") -> tuple[str, str]:
    acciones, bloques = _acciones(targets, prefijo)
    contenido = (
        "[Desktop Entry]\n"
        "Type=Service\n"
        f"Name={SUBMENU}\n"
        "Comment=Convierte archivos localmente\n"
        "ServiceTypes=KonqPopupMenu/Plugin\n"
        f"MimeType={mime}\n"
        "X-KDE-Priority=TopLevel\n"
        # La clave va aquí, en Desktop Entry: KDE la usa para agrupar
        f"X-KDE-Submenu={SUBMENU}\n"
        f"Actions={acciones}\n"
        "\n"
        f"{bloques}"
    )
    return f"{nombre}.desktop", contenido


def servicios() -> dict[str, str]:
    """Nombre de archivo -> contenido .desktop."""
    definiciones = [
        ("conversor-abrir", "all/allfiles;inode/directory;", [ABRIR_TARGET], "00"),
        ("conversor-imagen", "image/*;", formats.IMAGE_TARGETS, "10"),
        ("conversor-pdf", "application/pdf;", formats.PDF_TARGETS, "20"),
        ("conversor-markdown", "text/markdown;text/x-markdown;", formats.MD_TARGETS, "21"),
        (
            "conversor-writer",
            "application/msword;application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document;application/vnd.oasis.opendocument.text;"
            "application/rtf;text/plain;text/html;",
            formats.WRITER_TARGETS,
            "22",
        ),
        (
            "conversor-calc",
            "application/vnd.ms-excel;application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet;application/vnd.oasis.opendocument.spreadsheet;"
            "text/csv;",
            formats.CALC_TARGETS,
            "23",
        ),
        (
            "conversor-impress",
            "application/vnd.ms-powerpoint;application/vnd.openxmlformats-officedocument."
            "presentationml.presentation;application/vnd.oasis.opendocument.presentation;",
            formats.IMPRESS_TARGETS,
            "24",
        ),
        ("conversor-audio", "audio/*;", formats.AUDIO_TARGETS, "30"),
        ("conversor-video", "video/*;", formats.VIDEO_TARGETS, "40"),
        (
            "conversor-comprimir",
            "all/allfiles;inode/directory;",
            formats.ARCHIVE_TARGETS,
            "t",
        ),
        (
            "conversor-extraer",
            "application/zip;application/x-tar;application/gzip;application/x-gzip;"
            "application/x-compressed-tar;application/x-bzip2;application/x-xz;"
            "application/vnd.rar;application/x-rar;application/x-7z-compressed;"
            "application/zstd;",
            [formats.EXTRACT_TARGET],
            "z",
        ),
    ]

    resultado: dict[str, str] = {}
    for nombre, mime, targets, prefijo in definiciones:
        archivo, contenido = _servicio(nombre, mime, targets, prefijo)
        resultado[archivo] = contenido
    return resultado


def instalar(destino: Path = DESTINO) -> list[Path]:
    destino.mkdir(parents=True, exist_ok=True)
    escritos: list[Path] = []
    for nombre, contenido in servicios().items():
        ruta = destino / nombre
        ruta.write_text(contenido, encoding="utf-8")
        # KIO solo autoriza menús ejecutables fuera de las rutas del sistema
        ruta.chmod(0o755)
        escritos.append(ruta)
    return escritos


def desinstalar(destino: Path = DESTINO) -> int:
    eliminados = 0
    for nombre in servicios():
        ruta = destino / nombre
        if ruta.exists():
            ruta.unlink()
            eliminados += 1
    return eliminados


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"Menús de Dolphin para {NOMBRE_APP}")
    parser.add_argument("--instalar", action="store_true", help="instala los menús")
    parser.add_argument("--desinstalar", action="store_true", help="los elimina")
    parser.add_argument("--destino", type=Path, default=DESTINO)
    args = parser.parse_args(argv)

    if args.desinstalar:
        total = desinstalar(args.destino)
        print(f"Menús eliminados: {total}")
        return 0

    escritos = instalar(args.destino)
    for ruta in escritos:
        print(f"✓ {ruta}")
    print(f"\n{len(escritos)} menús instalados en {args.destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
