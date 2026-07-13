"""BLE discovery helpers for supported liquid coolers."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Iterable

from bleak import BleakScanner
from bleak.backends.device import BLEDevice

SUPPORTED_NAME_FRAGMENTS = ("LCT21001", "LCT22002")


def is_supported_name(name: str | None) -> bool:
    normalized = (name or "").casefold()
    return any(fragment.casefold() in normalized for fragment in SUPPORTED_NAME_FRAGMENTS)


async def discover_coolers(timeout: float = 8.0) -> list[BLEDevice]:
    devices = await BleakScanner.discover(timeout=timeout)
    return [device for device in devices if is_supported_name(device.name)]


def select_cooler(devices: Iterable[BLEDevice], address: str | None = None) -> BLEDevice | None:
    candidates = list(devices)
    if address is not None:
        wanted = address.casefold()
        return next((device for device in candidates if device.address.casefold() == wanted), None)
    return candidates[0] if candidates else None


async def _scan_and_print(timeout: float) -> int:
    devices = await discover_coolers(timeout)
    if not devices:
        print("No LCT21001/LCT22002 cooler found.")
        return 1
    for device in devices:
        print(f"{device.address}\t{device.name or '(unnamed)'}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan for TongFang LCT liquid coolers")
    parser.add_argument("--timeout", type=float, default=8.0, help="scan duration in seconds")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_scan_and_print(args.timeout)))


if __name__ == "__main__":
    main()
