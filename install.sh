#!/usr/bin/env bash
# Instala Conversor en el usuario actual (sin sudo).
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin"
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"

echo "Comprobando dependencias…"

# Sugerencia según la distro. No instala nada ni usa sudo.
sugerir_paquetes() {
    local id="" like=""
    if [ -r /etc/os-release ]; then
        . /etc/os-release
        id="${ID:-}"
        like="${ID_LIKE:-}"
    fi
    case " $id $like " in
        *arch*|*cachyos*|*manjaro*)
            echo "sudo pacman -S python python-pip python-gobject gtk4 imagemagick ffmpeg libreoffice-fresh poppler ghostscript libarchive libnotify"
            ;;
        *debian*|*ubuntu*)
            echo "sudo apt install python3-gi gir1.2-gtk-4.0 python3-venv python3-pip imagemagick ffmpeg libreoffice poppler-utils ghostscript libarchive-tools libnotify-bin"
            ;;
        *fedora*)
            echo "sudo dnf install python3-gobject gtk4 python3-pip python3-devel ImageMagick ffmpeg libreoffice poppler-utils ghostscript libarchive libnotify"
            ;;
        *suse*)
            echo "sudo zypper install gtk4 typelib-1_0-Gtk-4_0 python3-gobject python3-pip python3-virtualenv ImageMagick ffmpeg libreoffice poppler-tools ghostscript libarchive-tools libnotify-tools"
            ;;
        *)
            echo "Instala con tu gestor: python3, GTK4/Gtk-4.0, ImageMagick, ffmpeg, LibreOffice, poppler, ghostscript, bsdtar y libnotify."
            ;;
    esac
}

faltan=()
for cmd in python3 ffmpeg libreoffice pdftoppm pdftotext pdfinfo bsdtar notify-send; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        faltan+=("$cmd")
    fi
done
# ImageMagick 7 usa «magick»; ImageMagick 6 usa «convert».
if ! command -v magick >/dev/null 2>&1 && ! command -v convert >/dev/null 2>&1; then
    faltan+=("imagemagick")
fi
if ! python3 -c "import gi; gi.require_version('Gtk','4.0')" >/dev/null 2>&1; then
    faltan+=("python-gobject/GTK4")
fi
if [ ${#faltan[@]} -gt 0 ]; then
    echo "AVISO: falta(n): ${faltan[*]}"
    echo "Este script no instala paquetes del sistema. Instálalos antes:"
    echo "  $(sugerir_paquetes)"
fi

mkdir -p "$BIN" "$APPS" "$ICONS"
chmod +x "$DIR/bin/conversor" "$DIR/bin/conversor-cli"

ln -sf "$DIR/bin/conversor" "$BIN/conversor"
ln -sf "$DIR/bin/conversor-cli" "$BIN/conversor-cli"
install -m 644 "$DIR/icono.svg" "$ICONS/converter.svg"

cat > "$APPS/conversor.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Conversor
Comment=Convierte imágenes, documentos, audio, vídeo y comprimidos
Exec=$BIN/conversor %F
Icon=converter
Terminal=false
Categories=Utility;FileTools;
Keywords=convertir;conversor;imagen;pdf;audio;vídeo;
EOF

echo "Preparando «Quitar fondo» (rembg, solo la primera vez)…"
if [ ! -x "$DIR/.venv/bin/python" ]; then
    python3 -m venv "$DIR/.venv"
fi
if ! "$DIR/.venv/bin/python" -c "import rembg" >/dev/null 2>&1; then
    if ! "$DIR/.venv/bin/pip" install -q 'rembg[cpu]'; then
        echo "AVISO: no se pudo instalar rembg; «Quitar fondo» no estará disponible."
    fi
fi
if "$DIR/.venv/bin/python" -c "import rembg" >/dev/null 2>&1; then
    if ! "$DIR/.venv/bin/python" -c "from rembg import new_session; new_session('u2net')" >/dev/null 2>&1; then
        echo "AVISO: no se pudo descargar el modelo u2net (se intentará de nuevo al usarlo)."
    fi
fi

echo "Instalando menús de Dolphin…"
PYTHONPATH="$DIR" python3 -m conversor.servicemenu --instalar

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 >/dev/null 2>&1 || true
elif command -v kbuildsycoca5 >/dev/null 2>&1; then
    kbuildsycoca5 >/dev/null 2>&1 || true
fi

echo
echo "Listo. Abre «Conversor» desde el menú de aplicaciones,"
echo "o haz clic derecho en Dolphin sobre un archivo → Convertir con Conversor"
