#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 antarest47
"""Register/unregister a KDE Plasma global shortcut for a .desktop launcher
on the running kglobalaccel, so it works without logging out.

  kde-shortcut.py set   ergo-autopair.desktop "Ctrl+Shift+M"
  kde-shortcut.py unset ergo-autopair.desktop
  kde-shortcut.py owner "Ctrl+Shift+M"      # who uses this shortcut

Exit codes for set: 0 ok, 3 shortcut already taken, 1 other error.
"""
import sys
import dbus

MODS = {"shift": 0x02000000, "ctrl": 0x04000000, "control": 0x04000000,
        "alt": 0x08000000, "meta": 0x10000000, "super": 0x10000000}
NAMED = {"space": 0x20, "return": 0x01000004, "enter": 0x01000005,
         "tab": 0x01000001, "pause": 0x01000008, "print": 0x01000009,
         "home": 0x01000010, "end": 0x01000011, "insert": 0x01000006}


def parse(seq):
    code = 0
    for part in seq.split("+"):
        p = part.strip().lower()
        if p in MODS:
            code |= MODS[p]
        elif p in NAMED:
            code |= NAMED[p]
        elif len(p) == 1:
            code |= ord(p.upper())
        elif p[0] == "f" and p[1:].isdigit():
            code |= 0x01000030 + int(p[1:]) - 1
        else:
            raise ValueError(f"unsupported key: {part}")
    return code


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("set", "unset", "owner"):
        sys.exit(__doc__)
    cmd, component = sys.argv[1], sys.argv[2]
    bus = dbus.SessionBus()
    kga = dbus.Interface(bus.get_object("org.kde.kglobalaccel", "/kglobalaccel"),
                         "org.kde.KGlobalAccel")

    def owner(key):
        """(componentUnique, 'Component / Action') currently using key, or None."""
        for path in kga.allComponents():
            comp = dbus.Interface(bus.get_object("org.kde.kglobalaccel", path),
                                  "org.kde.kglobalaccel.Component")
            for info in comp.allShortcutInfos():
                if key in [int(k) for k in info[6]]:
                    return str(info[2]), f"{info[3]} / {info[1]}"
        return None

    if cmd == "owner":
        found = owner(parse(sys.argv[2]))
        print(found[1] if found else "unknown")
        return 0
    action_id = [component, "_launch", component.removesuffix(".desktop"), "Launch"]

    if cmd == "unset":
        kga.setShortcutKeys(action_id, dbus.Array([], signature="(ai)"), dbus.UInt32(0x4))
        kga.unregister(component, "_launch")
        return 0

    key = parse(sys.argv[3])
    keyseq = dbus.Struct([dbus.Array([key, 0, 0, 0], signature="i")], signature=None)
    if not kga.globalShortcutAvailable(keyseq, component):
        found = owner(key)
        if not found or found[0] != component:   # taken by someone else
            return 3
    kga.doRegister(action_id)
    result = kga.setShortcutKeys(action_id, dbus.Array([keyseq], signature="(ai)"),
                                 dbus.UInt32(0x4))  # NoAutoloading: force our keys
    if not result or int(result[0][0][0]) != key:
        print("kglobalaccel did not accept the shortcut.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
