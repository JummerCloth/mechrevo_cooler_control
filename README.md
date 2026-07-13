# Mechrevo Cooler Control

A small standalone Linux controller for the TongFang `LCT21001` and `LCT22002`
Bluetooth LE liquid coolers. It is based on the protocol used by TUXEDO Aquaris.

The detected local device is:

```text
DA:84:29:98:12:0F  CoolingSystem LCT22002
```

## Run

Python 3.11+, BlueZ, Tk, and a working Bluetooth adapter are required.

```bash
cd ~/projects/mechrevo-cooler-control
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/mechrevo-cooler
```

A home-directory launcher is also installed, so the normal command is simply:

```bash
~/cooler
```

Or, from the home directory:

```bash
./cooler
```

The GUI scans and connects automatically. On connection it applies a default
70% fan speed, the Aquaris default pump setting (60% duty at 8 V), and sets both
the side light and the big fan LEDs to rainbow breathe. Closing the window or
pressing **Disconnect** sends the known reset packet and then disconnects from BLE.

The side light and the illuminated large fan have separate color and animation
controls. Fan lighting uses the LCT22002-only `0x33` command.

If the cooler is unavailable, the application does not scan again in the
background. Press **Connect** when you want to try again.

You can also scan without opening the GUI:

```bash
.venv/bin/mechrevo-cooler-scan
```

## Auto-connect on boot

A headless background daemon connects to the cooler automatically whenever it is
detected and applies the same defaults (70% fan, pump, rainbow-breathe lighting).
It reconnects on its own if the cooler was off at boot or the link later drops.

Install it as a systemd service so it runs after every reboot:

```bash
sudo contrib/install-service.sh
```

This enables `mechrevo-cooler.service` (starting at the next boot). Manage it with:

```bash
sudo systemctl start mechrevo-cooler.service    # start now
sudo systemctl status mechrevo-cooler.service
journalctl -u mechrevo-cooler.service -f        # follow logs
```

Because BLE allows only one connection at a time, the daemon and the GUI must not
both hold the cooler — but you do not have to manage this yourself. The GUI
automatically **stops** the service while it is connected and **starts** it again
when you disconnect or close the window. The installer adds a polkit rule
(`/etc/polkit-1/rules.d/49-mechrevo-cooler.rules`) so this happens without a
password prompt. You can also run the daemon directly for testing:

```bash
.venv/bin/mechrevo-cooler-daemon --log-level DEBUG
```

## Safety

Low fan speeds can create electrical noise and may provide insufficient cooling.
The pump is initialized automatically and is deliberately not exposed as a normal
GUI control. Disconnect the cooler before physically unplugging its hoses or power.

The reset command is inherited from TUXEDO Control Center and is not documented by
the cooler manufacturer. TUXEDO describes it only as appearing to reset or turn off
configured parameters.

## Protocol

The cooler uses Nordic UART Service UUIDs:

```text
Service: 6e400001-b5a3-f393-e0a9-e50e24dcca9e
Write:   6e400002-b5a3-f393-e0a9-e50e24dcca9e
Notify:  6e400003-b5a3-f393-e0a9-e50e24dcca9e
```

Control frames are eight bytes and have no checksum:

```text
FE command enabled arg1 arg2 arg3 arg4 EF
```

## Tests

```bash
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests
```
