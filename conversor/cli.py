"""Interfaz de línea de comandos.

Se usa desde el menú de Dolphin y también directamente en la terminal:

    conversor-cli --to png foto.jpg
    conversor-cli --to sin_fondo foto.jpg
    conversor-cli --to pdf informe.docx
    conversor-cli --to zip carpeta/
    conversor-cli --extraer paquete.tar.gz
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from . import formats
from .engine import ConversionError, comprimir, convertir


def _notificar(titulo: str, mensaje: str, error: bool = False) -> None:
    if shutil.which("notify-send"):
        cmd = ["notify-send", "-a", "Conversor", "-i", "converter"]
        if error:
            cmd += ["-u", "critical"]
        cmd += [titulo, mensaje]
        try:
            subprocess.run(cmd, check=False, capture_output=True, timeout=10)
            return
        except (OSError, subprocess.TimeoutExpired):
            pass
    if error and shutil.which("kdialog"):
        try:
            subprocess.run(["kdialog", "--error", mensaje], check=False,
                           capture_output=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass


def _resumen(resultados: list[Path], errores: list[str]) -> str:
    partes: list[str] = []
    if resultados:
        if len(resultados) == 1:
            partes.append(f"Creado: {resultados[0].name}")
        else:
            partes.append(f"{len(resultados)} archivos creados")
    if errores:
        partes.append(f"{len(errores)} con error")
    return " · ".join(partes) if partes else "Sin cambios"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="conversor-cli",
        description="Convierte archivos localmente, sin subirlos a ningún sitio.",
    )
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--to", metavar="FORMATO",
                       help="formato de destino (png, pdf, mp3, zip...)")
    grupo.add_argument("--extraer", action="store_true",
                       help="extrae los comprimidos indicados")
    grupo.add_argument("--listar", action="store_true",
                       help="muestra los formatos disponibles")
    parser.add_argument("--quality", type=int, default=90,
                        help="calidad para imágenes (1-100, por defecto 90)")
    parser.add_argument("--quiet", action="store_true",
                        help="no muestra notificaciones de escritorio")
    parser.add_argument("archivos", nargs="*", help="archivos o carpetas")

    args = parser.parse_args(argv)

    if args.listar:
        for target in formats.all_targets():
            print(f"{target.ext:10} {target.category:12} {target.label}")
        return 0

    if not args.archivos:
        print("Error: no indicaste ningún archivo", file=sys.stderr)
        return 2

    rutas = [Path(p) for p in args.archivos]
    resultados: list[Path] = []
    errores: list[str] = []

    if args.extraer:
        destino = formats.EXTRACT_TARGET
        for ruta in rutas:
            try:
                resultados.extend(convertir(ruta, destino, args.quality))
            except (ConversionError, ValueError) as exc:
                errores.append(f"{ruta.name}: {exc}")
                print(f"✗ {ruta.name}: {exc}", file=sys.stderr)
            else:
                print(f"✓ {ruta.name}", file=sys.stderr)
    else:
        target = formats.target_by_ext(args.to.lower())
        if target is None:
            print(f"Error: formato desconocido «{args.to}»", file=sys.stderr)
            return 2

        if target.ext in {"zip", "tar.gz"}:
            try:
                resultados = comprimir(rutas, target)
                print(f"✓ {resultados[0].name}", file=sys.stderr)
            except (ConversionError, ValueError, OSError) as exc:
                errores.append(str(exc))
                print(f"✗ {exc}", file=sys.stderr)
        else:
            for ruta in rutas:
                try:
                    generados = convertir(ruta, target, args.quality)
                    resultados.extend(generados)
                    print(f"✓ {ruta.name} → {', '.join(p.name for p in generados)}",
                          file=sys.stderr)
                except (ConversionError, ValueError) as exc:
                    errores.append(f"{ruta.name}: {exc}")
                    print(f"✗ {ruta.name}: {exc}", file=sys.stderr)
                except OSError as exc:
                    errores.append(f"{ruta.name}: {exc}")
                    print(f"✗ {ruta.name}: {exc}", file=sys.stderr)

    if not args.quiet:
        _notificar(
            "Conversión terminada" if not errores else "Conversión con errores",
            _resumen(resultados, errores) if not errores else "\n".join(errores[:5]),
            error=bool(errores),
        )

    return 0 if not errores else 1


if __name__ == "__main__":
    raise SystemExit(main())
