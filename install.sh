#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 antarest47
# ergo-autopair installer: installs the script for the current user and binds
# a keyboard shortcut (KDE Plasma and GNOME are set up automatically).
#
#   ./install.sh                         # shortcut Ctrl+Shift+M
#   ./install.sh --shortcut "Ctrl+Alt+B" # another shortcut (KDE syntax)
#   ./install.sh --name "MX Anywhere"    # another mouse (name prefix)
#   ./install.sh --no-shortcut
set -euo pipefail

APP=ergo-autopair
SHORTCUT="Ctrl+Shift+M"
NAME=""
DO_SHORTCUT=1
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
BIN="$BIN_DIR/$APP"
DESKTOP_FILE="$APPS_DIR/$APP.desktop"

while [ $# -gt 0 ]; do
    case "$1" in
        --shortcut) SHORTCUT="$2"; shift 2 ;;
        --name) NAME="$2"; shift 2 ;;
        --no-shortcut) DO_SHORTCUT=0; shift ;;
        -h|--help) sed -n '4,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $1" >&2; exit 2 ;;
    esac
done

say()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m  %s\n' "$*" >&2; }

if [ "$(id -u)" -eq 0 ]; then
    warn "Run this as your normal user, not root (it installs into your home)."
    exit 1
fi

# --- 1. dependencies ---------------------------------------------------------
if ! command -v bluetoothctl >/dev/null 2>&1; then
    warn "BlueZ (bluetoothctl) not found. Install the 'bluez' package first."
fi

if ! python3 -c 'import dbus, gi; from gi.repository import GLib' 2>/dev/null; then
    if   command -v apt-get >/dev/null; then PKG_CMD="sudo apt-get install -y python3-dbus python3-gi"
    elif command -v dnf     >/dev/null; then PKG_CMD="sudo dnf install -y python3-dbus python3-gobject"
    elif command -v pacman  >/dev/null; then PKG_CMD="sudo pacman -S --needed python-dbus python-gobject"
    elif command -v zypper  >/dev/null; then PKG_CMD="sudo zypper install -y python3-dbus-python python3-gobject"
    else PKG_CMD=""; fi
    if [ -z "$PKG_CMD" ]; then
        warn "Missing Python modules dbus and gi (PyGObject). Install them with your package manager."
        exit 1
    fi
    say "Missing Python modules dbus / gi. Needed command:"
    echo "    $PKG_CMD"
    read -r -p "Run it now? [y/N] " ans
    case "$ans" in [yYsS]*) $PKG_CMD ;; *) echo "Aborted."; exit 1 ;; esac
fi

# --- 2. script and launcher --------------------------------------------------
say "Installing $BIN"
install -Dm755 "$HERE/$APP.py" "$BIN"

EXEC="$BIN"
[ -n "$NAME" ] && EXEC="$BIN --name \"$NAME\""

say "Installing launcher $DESKTOP_FILE"
mkdir -p "$APPS_DIR"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Bluetooth mouse re-pair
Comment=Re-pair the mouse after putting it in Bluetooth pairing mode
Exec=$EXEC
Icon=input-mouse
Terminal=false
Categories=Settings;HardwareSettings;
EOF
command -v update-desktop-database >/dev/null && update-desktop-database -q "$APPS_DIR" || true

# --- 3. keyboard shortcut ----------------------------------------------------
kde_shortcut() {
    local kw
    kw="$(command -v kwriteconfig6 || command -v kwriteconfig5 || true)"
    [ -z "$kw" ] && { warn "kwriteconfig not found; set the shortcut by hand."; return 1; }
    # Register on the running kglobalaccel first: it refuses taken shortcuts.
    local rc=0
    python3 "$HERE/tools/kde-shortcut.py" set "$APP.desktop" "$SHORTCUT" || rc=$?
    case $rc in
        0) ;;
        3) warn "$SHORTCUT is already used by: $(python3 "$HERE/tools/kde-shortcut.py" owner "$SHORTCUT")"
           warn "Not changed. Re-run with --shortcut \"...\" to pick another one."
           BOUND=0; return 0 ;;
        *) warn "Could not reach kglobalaccel; the shortcut will work after you log out and back in." ;;
    esac
    "$kw" --file kglobalshortcutsrc --group services --group "$APP.desktop" \
          --key _launch "$SHORTCUT"
}

gnome_shortcut() {
    # GNOME syntax: <Control><Shift>m
    local g path list
    g="$(sed -E 's/Ctrl\+/<Control>/I; s/Shift\+/<Shift>/I; s/Alt\+/<Alt>/I; s/(Meta|Super)\+/<Super>/I' <<<"$SHORTCUT")"
    g="${g%?}$(tr '[:upper:]' '[:lower:]' <<<"${g: -1}")"
    path="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/$APP/"
    list="$(gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings)"
    if [[ "$list" != *"$path"* ]]; then
        if [[ "$list" == "@as []" || "$list" == "[]" ]]; then list="['$path']"
        else list="${list%]}, '$path']"; fi
        gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "$list"
    fi
    local schema="org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:$path"
    gsettings set "$schema" name "Bluetooth mouse re-pair"
    gsettings set "$schema" command "$EXEC"
    gsettings set "$schema" binding "$g"
}

BOUND=$DO_SHORTCUT
if [ "$DO_SHORTCUT" -eq 1 ]; then
    case "${XDG_CURRENT_DESKTOP:-}" in
        *KDE*)   say "Binding $SHORTCUT (KDE Plasma)"; kde_shortcut ;;
        *GNOME*|*Unity*|*Budgie*)
                 say "Binding $SHORTCUT (GNOME)"; gnome_shortcut ;;
        *)       warn "Desktop '${XDG_CURRENT_DESKTOP:-unknown}' not supported for automatic shortcuts."
                 warn "Bind $SHORTCUT to this command in your desktop settings: $EXEC"
                 BOUND=0 ;;
    esac
fi

say "Done."
echo "    Put the mouse in pairing mode (hold the button until the BT light blinks fast),"
if [ "$BOUND" -eq 1 ]; then echo "    then press $SHORTCUT, or run: $APP"
else echo "    then run: $APP"; fi
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) warn "$BIN_DIR is not in your PATH; the shortcut still works." ;; esac
