#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 antarest47
# Removes ergo-autopair and its keyboard shortcut. Bluetooth pairings are kept.
set -uo pipefail

APP=ergo-autopair
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="${XDG_BIN_HOME:-$HOME/.local/bin}/$APP"
DESKTOP_FILE="${XDG_DATA_HOME:-$HOME/.local/share}/applications/$APP.desktop"

say() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }

case "${XDG_CURRENT_DESKTOP:-}" in
    *KDE*)
        say "Removing KDE shortcut"
        python3 "$HERE/tools/kde-shortcut.py" unset "$APP.desktop" 2>/dev/null || true
        kw="$(command -v kwriteconfig6 || command -v kwriteconfig5 || true)"
        [ -n "$kw" ] && "$kw" --file kglobalshortcutsrc --group services \
            --group "$APP.desktop" --key _launch --delete
        ;;
    *GNOME*|*Unity*|*Budgie*)
        say "Removing GNOME shortcut"
        path="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/$APP/"
        list="$(gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings)"
        list="$(sed -E "s#, '$path'##; s#'$path', ##; s#'$path'##" <<<"$list")"
        [ "$list" = "[]" ] && list="@as []"
        gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "$list"
        gsettings reset-recursively \
            "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:$path" 2>/dev/null || true
        ;;
esac

say "Removing files"
rm -f "$BIN" "$DESKTOP_FILE"
say "Done."
