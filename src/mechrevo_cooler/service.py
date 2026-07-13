"""Headless background service that keeps the cooler configured.

Scans for a supported cooler, connects when one is detected, applies the default
settings (70% fan, Aquaris pump defaults, rainbow-breathe lighting), and then
waits. If the link drops — or the cooler was not present at boot — it rescans and
reconnects automatically. Intended to be run under systemd so the cooler is
configured after every reboot as soon as it is detected.

Note: BLE allows a single connection at a time, so this daemon and the GUI must
not both hold the cooler. Stop the service before using the GUI, and vice versa.
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from .device import CoolerDevice
from .protocol import RGBMode
from .scanner import discover_coolers, select_cooler

LOGGER = logging.getLogger("mechrevo_cooler.service")

DEFAULT_ADDRESS = "DA:84:29:98:12:0F"
DEFAULT_FAN_SPEED = 70
DEFAULT_RGB = (255, 0, 0)
DEFAULT_RGB_MODE = RGBMode.RAINBOW_BREATHE


async def _acquire(address: str | None, timeout: float):
    """Return a detected cooler advertisement, or ``None`` if none is present."""
    devices = await discover_coolers(timeout=timeout)
    if not devices:
        return None
    # Prefer the requested address, but fall back to any supported advertisement
    # since the LCT random address can change between boots.
    return select_cooler(devices, address) or select_cooler(devices)


async def run(
    address: str | None = DEFAULT_ADDRESS,
    *,
    fan_speed: int = DEFAULT_FAN_SPEED,
    rgb: tuple[int, int, int] = DEFAULT_RGB,
    rgb_mode: RGBMode = DEFAULT_RGB_MODE,
    scan_timeout: float = 6.0,
    retry_interval: float = 10.0,
) -> None:
    """Continuously keep a detected cooler connected and configured."""
    loop = asyncio.get_running_loop()
    while True:
        try:
            target = await _acquire(address, scan_timeout)
        except Exception as error:  # BlueZ can raise transiently while (re)starting.
            LOGGER.warning("scan failed: %s", error)
            await asyncio.sleep(retry_interval)
            continue

        if target is None:
            LOGGER.debug("no cooler detected; rescanning in %ss", retry_interval)
            await asyncio.sleep(retry_interval)
            continue

        device = CoolerDevice(target)
        disconnected = asyncio.Event()
        device.on_disconnect(lambda: loop.call_soon_threadsafe(disconnected.set))
        try:
            LOGGER.info("cooler detected (%s); connecting", getattr(target, "address", target))
            await device.connect()
            await device.initialize(fan_speed, rgb=rgb, rgb_mode=rgb_mode)
            LOGGER.info("connected and configured (fan %s%%, rainbow breathe)", fan_speed)
            await disconnected.wait()
            LOGGER.info("cooler disconnected; will rescan")
        except Exception as error:
            LOGGER.warning("connection attempt failed: %s", error)
            try:
                await device.disconnect(reset_device=False)
            except Exception:
                pass
            await asyncio.sleep(retry_interval)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Background connector for TongFang LCT liquid coolers"
    )
    parser.add_argument(
        "--address",
        default=DEFAULT_ADDRESS,
        help="preferred Bluetooth address (falls back to any supported cooler)",
    )
    parser.add_argument(
        "--fan-speed",
        type=int,
        default=DEFAULT_FAN_SPEED,
        help="fan speed percent applied on connect",
    )
    parser.add_argument(
        "--scan-timeout", type=float, default=6.0, help="per-scan duration in seconds"
    )
    parser.add_argument(
        "--retry-interval",
        type=float,
        default=10.0,
        help="delay before rescanning when no cooler is present",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        help="logging level (DEBUG, INFO, WARNING, ...)",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    try:
        asyncio.run(
            run(
                args.address or None,
                fan_speed=args.fan_speed,
                scan_timeout=args.scan_timeout,
                retry_interval=args.retry_interval,
            )
        )
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
