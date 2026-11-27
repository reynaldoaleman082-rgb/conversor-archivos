"""Proceso auxiliar que quita el fondo con rembg.

Se ejecuta con el Python del entorno virtual del proyecto (.venv), no con el
Python del sistema. Recibe dos rutas: imagen de entrada (PNG) y salida (PNG).
"""

from __future__ import annotations

import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Uso: quitar_fondo.py entrada.png salida.png", file=sys.stderr)
        return 2

    entrada = Path(argv[0])
    salida = Path(argv[1])

    try:
        from rembg import new_session, remove
    except ImportError as exc:
        print(f"Falta rembg en el entorno virtual: {exc}", file=sys.stderr)
        return 3

    try:
        datos = entrada.read_bytes()
        # u2net es el modelo general: funciona con personas, animales y objetos.
        sesion = new_session("u2net")
        resultado = remove(datos, session=sesion)
        salida.write_bytes(resultado)
    except Exception as exc:  # rembg puede fallar con modelos o imágenes raras
        print(f"No se pudo quitar el fondo: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
