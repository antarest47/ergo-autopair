# ergo-autopair

Re-pair a Bluetooth mouse on Linux with one keyboard shortcut.

*[Español más abajo](#español)*

## Why

Some mice, such as the **ERGO M575S**, don't keep their Bluetooth pairing
when you switch them to their USB receiver and back. Every time you return to
Bluetooth you have to put the mouse in pairing mode and pair it again from the
Bluetooth settings.

`ergo-autopair` turns that into: **hold the mouse button → press
`Ctrl+Shift+M` → done.**

It finds the mouse by its **name**, not by its MAC address, so it keeps working
even if the address changes. It also removes the stale pairing first, which is
what usually blocks reconnection.

## Requirements

- Linux with **BlueZ** (`bluetoothctl`)
- Python 3 with `dbus` and `gi` (PyGObject). The installer offers to install them.
- Shortcut set up automatically on **KDE Plasma** (5/6) and **GNOME**. On other
  desktops, bind the command `ergo-autopair` yourself.

Tested on Debian with KDE Plasma 6 and BlueZ 5.88 using an ERGO M575S.

## Install

```bash
git clone https://github.com/antarest47/ergo-autopair.git
cd ergo-autopair
./install.sh
```

Options:

```bash
./install.sh --shortcut "Ctrl+Alt+B"     # a different shortcut
./install.sh --name "MX Anywhere"       # a different mouse (name prefix)
./install.sh --no-shortcut              # only install the command
```

On KDE, if the shortcut is already used by something else, the installer tells
you what uses it and leaves it alone; pick another with `--shortcut`.

It installs into your home only (`~/.local/bin`, `~/.local/share/applications`),
no root needed except for missing packages.

## Use

1. Hold the mouse's connection button until the Bluetooth light **blinks fast**.
2. Press **`Ctrl+Shift+M`** (or run `ergo-autopair` in a terminal).
3. A notification tells you when it is connected (usually a few seconds).

```
ergo-autopair [-n NAME] [-t TIMEOUT] [-q]
  -n, --name     device name prefix (default: "ERGO M575")
  -t, --timeout  seconds to scan (default: 30)
  -q, --no-notify
```

To find your mouse's name: put it in pairing mode, run `bluetoothctl`, then
`scan on`, and look for it in the list.

## Uninstall

```bash
./uninstall.sh
```

## How it works

Talking to BlueZ over D-Bus, it:

1. removes any stored device whose name matches (old keys, old address),
2. starts an LE scan and waits for a device whose name matches,
3. pairs, trusts and connects it, using a temporary `NoInputNoOutput` agent so
   no confirmation dialog interrupts the process.

## Disclaimer

Independent project, not affiliated with or endorsed by Logitech. Product names
are trademarks of their respective owners and are used only to describe
compatibility.

---

## Español

Vuelve a emparejar un mouse Bluetooth en Linux con un atajo de teclado.

Algunos mouse, como el **ERGO M575S**, pierden el emparejamiento Bluetooth
cada vez que cambias al receptor USB y vuelves. Con `ergo-autopair` basta con
**mantener apretado el botón del mouse hasta que la luz parpadee rápido y
pulsar `Ctrl+Shift+M`**. El mouse se busca por su nombre (no por MAC) y el
emparejamiento viejo se borra antes de volver a emparejar.

### Instalación

```bash
git clone https://github.com/antarest47/ergo-autopair.git
cd ergo-autopair
./install.sh
```

Para usar otro atajo: `./install.sh --shortcut "Ctrl+Alt+B"`. Para otro mouse:
`./install.sh --name "Nombre del mouse"`. Para desinstalar: `./uninstall.sh`.

El atajo se configura solo en KDE Plasma y GNOME. En otros escritorios, asigna
tú el comando `ergo-autopair` a un atajo.

## License

MIT
