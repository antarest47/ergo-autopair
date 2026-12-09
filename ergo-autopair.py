#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 antarest47
"""ergo-autopair: re-pair a Bluetooth LE mouse in one step.

Some mice (e.g. the ERGO M575S) lose their Bluetooth pairing every time you
switch them back from the USB receiver, and may come back with a new random
address. This script finds the mouse by name, not by address, and pairs it.

Usage:
  1. Put the mouse in pairing mode (hold the connection button until the
     Bluetooth light blinks fast).
  2. Run: ergo-autopair            (or press the keyboard shortcut)

It removes stale pairings of the same mouse, scans, then pairs, trusts and
connects it, auto-accepting the mouse's "Just Works" pairing.
"""
import argparse
import sys
import time

try:
    import dbus
    import dbus.service
    import dbus.mainloop.glib
    from gi.repository import GLib
except ImportError as exc:
    sys.exit(f"Missing dependency ({exc}). Install python3-dbus and python3-gi "
             "(Debian/Ubuntu) or run install.sh.")

DEFAULT_NAME = "ERGO M575"
APPEARANCE_MOUSE = 962                                   # 0x03C2
LOGI_UUID = "0000fd72-0000-1000-8000-00805f9b34fb"       # vendor service UUID
AGENT_PATH = "/ergoautopair/agent"
BLUEZ = "org.bluez"
DEV_IFACE = "org.bluez.Device1"


def log(msg):
    print(msg, flush=True)


def notify(msg, enabled=True):
    if not enabled:
        return
    try:
        obj = dbus.SessionBus().get_object("org.freedesktop.Notifications",
                                           "/org/freedesktop/Notifications")
        dbus.Interface(obj, "org.freedesktop.Notifications").Notify(
            "ergo-autopair", 0, "input-mouse", "ergo-autopair", msg, [], {}, 4000)
    except Exception:
        pass


class Agent(dbus.service.Object):
    """NoInputNoOutput agent: accepts the mouse's Just Works pairing."""

    @dbus.service.method("org.bluez.Agent1", in_signature="", out_signature="")
    def Release(self):
        pass

    @dbus.service.method("org.bluez.Agent1", in_signature="os", out_signature="")
    def AuthorizeService(self, device, uuid):
        pass

    @dbus.service.method("org.bluez.Agent1", in_signature="o", out_signature="s")
    def RequestPinCode(self, device):
        return "0000"

    @dbus.service.method("org.bluez.Agent1", in_signature="o", out_signature="u")
    def RequestPasskey(self, device):
        return dbus.UInt32(0)

    @dbus.service.method("org.bluez.Agent1", in_signature="ouq", out_signature="")
    def DisplayPasskey(self, device, passkey, entered):
        pass

    @dbus.service.method("org.bluez.Agent1", in_signature="os", out_signature="")
    def DisplayPinCode(self, device, pincode):
        pass

    @dbus.service.method("org.bluez.Agent1", in_signature="ou", out_signature="")
    def RequestConfirmation(self, device, passkey):
        pass

    @dbus.service.method("org.bluez.Agent1", in_signature="o", out_signature="")
    def RequestAuthorization(self, device):
        pass

    @dbus.service.method("org.bluez.Agent1", in_signature="", out_signature="")
    def Cancel(self):
        pass


def main():
    ap = argparse.ArgumentParser(description="Re-pair a Bluetooth mouse found by name.")
    ap.add_argument("-n", "--name", default=DEFAULT_NAME,
                    help=f"device name prefix to look for (default: '{DEFAULT_NAME}')")
    ap.add_argument("-t", "--timeout", type=int, default=30,
                    help="seconds to scan before giving up (default: 30)")
    ap.add_argument("-q", "--no-notify", action="store_true",
                    help="do not show desktop notifications")
    args = ap.parse_args()
    show = not args.no_notify

    def matches(props):
        name = str(props.get("Name", props.get("Alias", "")))
        if name.startswith(args.name):
            return True
        # Fallback for the default mouse: a mouse advertising the vendor UUID.
        if args.name != DEFAULT_NAME:
            return False
        uuids = [str(u).lower() for u in props.get("UUIDs", [])]
        return int(props.get("Appearance", 0)) == APPEARANCE_MOUSE and LOGI_UUID in uuids

    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    bus = dbus.SystemBus()
    om = dbus.Interface(bus.get_object(BLUEZ, "/"), "org.freedesktop.DBus.ObjectManager")

    adapter_path = next((p for p, i in om.GetManagedObjects().items()
                         if "org.bluez.Adapter1" in i), None)
    if not adapter_path:
        notify("No Bluetooth adapter found", show)
        sys.exit("No Bluetooth adapter found")
    adapter_obj = bus.get_object(BLUEZ, adapter_path)
    adapter = dbus.Interface(adapter_obj, "org.bluez.Adapter1")
    dbus.Interface(adapter_obj, "org.freedesktop.DBus.Properties").Set(
        "org.bluez.Adapter1", "Powered", dbus.Boolean(True))

    # 1. Forget stale pairings of this mouse: its old keys are gone anyway.
    for path, ifaces in om.GetManagedObjects().items():
        dev = ifaces.get(DEV_IFACE)
        if dev and str(path).startswith(adapter_path) and matches(dev):
            log(f"Removing old entry {dev.get('Address')}")
            try:
                adapter.RemoveDevice(path)
            except dbus.DBusException as exc:
                log(f"  could not remove: {exc}")

    # Our own agent, so pairing never waits on a desktop dialog.
    Agent(bus, AGENT_PATH)
    mgr = dbus.Interface(bus.get_object(BLUEZ, "/org/bluez"), "org.bluez.AgentManager1")
    mgr.RegisterAgent(AGENT_PATH, "NoInputNoOutput")
    mgr.RequestDefaultAgent(AGENT_PATH)

    loop = GLib.MainLoop()
    found = {"path": None}

    def check(path, props):
        if found["path"] is None and str(path).startswith(adapter_path) and matches(props):
            found["path"] = str(path)
            loop.quit()

    def on_added(path, ifaces):
        if DEV_IFACE in ifaces:
            check(path, ifaces[DEV_IFACE])

    def on_changed(iface, changed, invalidated, path=None):
        if iface == DEV_IFACE and path:
            props = dbus.Interface(bus.get_object(BLUEZ, path),
                                   "org.freedesktop.DBus.Properties").GetAll(DEV_IFACE)
            check(path, props)

    bus.add_signal_receiver(on_added, dbus_interface="org.freedesktop.DBus.ObjectManager",
                            signal_name="InterfacesAdded")
    bus.add_signal_receiver(on_changed, dbus_interface="org.freedesktop.DBus.Properties",
                            signal_name="PropertiesChanged", path_keyword="path")

    # 2. Scan.
    adapter.SetDiscoveryFilter({"Transport": "le"})
    try:
        adapter.StartDiscovery()
    except dbus.DBusException as exc:
        if "InProgress" not in str(exc):
            raise
    log(f"Scanning up to {args.timeout}s for '{args.name}' in pairing mode...")
    notify("Searching for the mouse...", show)
    GLib.timeout_add_seconds(args.timeout, loop.quit)
    loop.run()
    try:
        adapter.StopDiscovery()
    except dbus.DBusException:
        pass

    if not found["path"]:
        mgr.UnregisterAgent(AGENT_PATH)
        log("Mouse not found. Is it in pairing mode (light blinking fast)?")
        notify("Mouse not found. Is it in pairing mode?", show)
        return 1

    dev_obj = bus.get_object(BLUEZ, found["path"])
    dev = dbus.Interface(dev_obj, DEV_IFACE)
    props = dbus.Interface(dev_obj, "org.freedesktop.DBus.Properties")
    addr = props.Get(DEV_IFACE, "Address")
    log(f"Found {addr}, pairing...")

    # 3. Pair, trust, connect. Retry: the first try right after a scan can fail.
    ok = False
    for attempt in range(3):
        try:
            if not props.Get(DEV_IFACE, "Paired"):
                dev.Pair(timeout=30)
            props.Set(DEV_IFACE, "Trusted", dbus.Boolean(True))
            if not props.Get(DEV_IFACE, "Connected"):
                dev.Connect(timeout=30)
            ok = True
            break
        except dbus.DBusException as exc:
            log(f"  attempt {attempt + 1} failed: {exc.get_dbus_name()}: {exc}")
            time.sleep(2)

    mgr.UnregisterAgent(AGENT_PATH)
    if ok:
        log(f"Paired and connected: {addr}")
        notify("Connected over Bluetooth ✔", show)
        return 0
    notify("Pairing failed", show)
    return 1


if __name__ == "__main__":
    sys.exit(main())
