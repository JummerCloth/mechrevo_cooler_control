"""Asynchronous BLE device interface for the liquid cooler."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from bleak import BleakClient
from bleak.backends.device import BLEDevice

from . import protocol


class CoolerConnectionError(RuntimeError):
    pass


class CoolerDevice:
    def __init__(self, device: BLEDevice | str) -> None:
        self._device = device
        self._client: BleakClient | None = None
        self._io_lock = asyncio.Lock()
        self._disconnect_callback: Callable[[], None] | None = None

    @property
    def is_connected(self) -> bool:
        return bool(self._client and self._client.is_connected)

    def on_disconnect(self, callback: Callable[[], None]) -> None:
        self._disconnect_callback = callback

    async def connect(self, timeout: float = 10.0) -> None:
        if self.is_connected:
            return
        self._client = BleakClient(self._device, disconnected_callback=self._on_disconnect, timeout=timeout)
        try:
            await self._client.connect()
            service = self._client.services.get_service(protocol.UART_SERVICE_UUID)
            if service is None or service.get_characteristic(protocol.UART_WRITE_UUID) is None:
                raise CoolerConnectionError("device does not expose the expected Nordic UART service")
        except Exception:
            if self._client.is_connected:
                await self._client.disconnect()
            self._client = None
            raise

    async def initialize(
        self,
        fan_speed: int = 70,
        *,
        rgb: tuple[int, int, int] = (255, 0, 0),
        rgb_mode: protocol.RGBMode = protocol.RGBMode.RAINBOW_BREATHE,
    ) -> None:
        """Apply the default fan, pump, and lighting settings on connect.

        Fan starts at 70%, the pump uses the Aquaris default (60% duty at 8 V),
        and both the side light and big fan LEDs are set to rainbow breathe.
        """
        await self.set_fan(fan_speed)
        await self.set_pump(60, protocol.PumpVoltage.V8)
        red, green, blue = rgb
        await self.set_rgb(red, green, blue, rgb_mode)
        await self.set_fan_led(red, green, blue, rgb_mode)

    async def disconnect(self, *, reset_device: bool = True) -> None:
        client = self._client
        if client is None:
            return
        if client.is_connected and reset_device:
            try:
                await self._write(protocol.reset())
            except Exception:
                # Still release BlueZ even if the cooler vanished first.
                pass
        if client.is_connected:
            await client.disconnect()
        self._client = None

    async def set_fan(self, speed_percent: int) -> None:
        await self._write(protocol.fan(speed_percent))

    async def fan_off(self) -> None:
        await self._write(protocol.fan_off())

    async def set_pump(
        self,
        duty_percent: int = 60,
        voltage: protocol.PumpVoltage = protocol.PumpVoltage.V8,
    ) -> None:
        await self._write(protocol.pump(duty_percent, voltage))

    async def pump_off(self) -> None:
        await self._write(protocol.pump_off())

    async def set_rgb(
        self,
        red: int,
        green: int,
        blue: int,
        mode: protocol.RGBMode = protocol.RGBMode.STATIC,
    ) -> None:
        await self._write(protocol.rgb(red, green, blue, mode))

    async def rgb_off(self) -> None:
        await self._write(protocol.rgb_off())

    async def set_fan_led(
        self,
        red: int,
        green: int,
        blue: int,
        mode: protocol.RGBMode = protocol.RGBMode.STATIC,
    ) -> None:
        await self._write(protocol.fan_led(red, green, blue, mode))

    async def fan_led_off(self) -> None:
        await self._write(protocol.fan_led_off())

    async def _write(self, data: bytes) -> None:
        async with self._io_lock:
            if not self.is_connected or self._client is None:
                raise CoolerConnectionError("cooler is not connected")
            await self._client.write_gatt_char(protocol.UART_WRITE_UUID, data, response=True)

    def _on_disconnect(self, _client: BleakClient) -> None:
        if self._disconnect_callback is not None:
            self._disconnect_callback()
