#!/bin/sh
set -e
cd "$(dirname "$0")"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/pixelcat/assets" \
         "$HOME/.local/share/applications" \
         "$HOME/.local/share/icons/hicolor/512x512/apps" \
         "$HOME/Desktop"
cp pixelcat.py "$HOME/.local/share/pixelcat/pixelcat.py"
cp assets/*.png "$HOME/.local/share/pixelcat/assets/"
cp pixelcat.png "$HOME/.local/share/icons/hicolor/512x512/apps/pixelcat.png"
cp pixelcat "$HOME/.local/bin/pixelcat"
chmod +x "$HOME/.local/bin/pixelcat"
# desktop entry with full paths so it works even if ~/.local/bin is not in PATH
sed -e "s|^Exec=.*|Exec=$HOME/.local/bin/pixelcat|" \
    -e "s|^Icon=.*|Icon=$HOME/.local/share/icons/hicolor/512x512/apps/pixelcat.png|" \
    pixelcat.desktop > "$HOME/.local/share/applications/pixelcat.desktop"
cp "$HOME/.local/share/applications/pixelcat.desktop" "$HOME/Desktop/pixelcat.desktop"
chmod +x "$HOME/Desktop/pixelcat.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$HOME/.local/share/applications" || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -f "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true
echo "Pixel Cat installed! Open it from the app menu or the Desktop icon."
if ! python3 -c "import PyQt5" 2>/dev/null; then
  echo "NOTE: PyQt5 is missing. Run: sudo apt install python3-pyqt5 python3-pynput"
fi
