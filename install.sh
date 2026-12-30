#!/usr/bin/env bash
# Instala o TuxSize para o usuário atual (sem sudo).
#   ./install.sh            instala
#   ./install.sh --uninstall remove
set -euo pipefail

APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/tuxsize"
BIN_DIR="$HOME/.local/bin"
DESK_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
SIZES="32 48 64 128 256 512"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${1:-}" == "--uninstall" ]]; then
    rm -rf "$APP_DIR" "$BIN_DIR/tuxsize" "$DESK_DIR/tuxsize.desktop" "$ICON_ROOT/scalable/apps/tuxsize.svg"
    for n in $SIZES; do rm -f "$ICON_ROOT/${n}x${n}/apps/tuxsize.png"; done
    command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$ICON_ROOT" 2>/dev/null || true
    command -v update-desktop-database >/dev/null && update-desktop-database "$DESK_DIR" 2>/dev/null || true
    echo "TuxSize removido. (Configurações em ~/.config/tuxsize mantidas.)"
    exit 0
fi

command -v python3 >/dev/null || { echo "ERRO: python3 não encontrado." >&2; exit 1; }

if ! python3 -c "import tkinter" 2>/dev/null; then
    echo "AVISO: tkinter não está instalado. Instale com:"
    if   command -v apt    >/dev/null; then echo "  sudo apt install python3-tk"
    elif command -v dnf    >/dev/null; then echo "  sudo dnf install python3-tkinter"
    elif command -v pacman >/dev/null; then echo "  sudo pacman -S tk"
    elif command -v zypper >/dev/null; then echo "  sudo zypper install python3-tk"
    else echo "  (pacote python3-tk / tkinter da sua distro)"; fi
fi

mkdir -p "$APP_DIR/assets" "$BIN_DIR" "$DESK_DIR"
install -m 755 "$SRC_DIR/tuxsize.py" "$APP_DIR/tuxsize.py"

# Ícone do app (janela + menu de aplicativos)
for n in $SIZES; do
    if [[ -f "$SRC_DIR/assets/tuxsize-$n.png" ]]; then
        install -D -m 644 "$SRC_DIR/assets/tuxsize-$n.png" "$APP_DIR/assets/tuxsize-$n.png"
        install -D -m 644 "$SRC_DIR/assets/tuxsize-$n.png" "$ICON_ROOT/${n}x${n}/apps/tuxsize.png"
    fi
done
rm -f "$ICON_ROOT/scalable/apps/tuxsize.svg"   # ícone antigo, se existir
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$ICON_ROOT" 2>/dev/null || true

cat > "$BIN_DIR/tuxsize" <<EOF
#!/usr/bin/env bash
exec python3 "$APP_DIR/tuxsize.py" "\$@"
EOF
chmod 755 "$BIN_DIR/tuxsize"


cat > "$DESK_DIR/tuxsize.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=TuxSize
GenericName=Analisador de espaço em disco
Comment=Veja o que ocupa espaço nas pastas e libere disco
Exec=$BIN_DIR/tuxsize %f
Icon=tuxsize
Terminal=false
Categories=System;Utility;FileTools;
Keywords=disco;espaço;uso de disco;du;pastas;limpeza;
StartupWMClass=Tuxsize
EOF

command -v update-desktop-database >/dev/null && update-desktop-database "$DESK_DIR" 2>/dev/null || true

echo "TuxSize instalado."
echo "  Menu de aplicativos: TuxSize"
echo "  Terminal:            tuxsize [PASTA]"
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) echo "  Obs.: adicione $BIN_DIR ao PATH para usar o comando 'tuxsize'.";; esac
