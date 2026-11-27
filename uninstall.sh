#!/usr/bin/env bash
# Desinstala Conversor del usuario actual (no borra el proyecto).
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="$HOME/.local/bin"
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"

rm -f "$BIN/conversor" "$BIN/conversor-cli"
rm -f "$APPS/conversor.desktop"
rm -f "$ICONS/converter.svg"
PYTHONPATH="$DIR" python3 -m conversor.servicemenu --desinstalar

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS" >/dev/null 2>&1 || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 >/dev/null 2>&1 || true
fi

echo "Conversor desinstalado. El código sigue en $DIR"
