"""Byte-level protocol for TongFang LCT21001/LCT22002 coolers."""

from __future__ import annotations

from enum import IntEnum

UART_SERVICE_UUID = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
UART_WRITE_UUID = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
UART_NOTIFY_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"

_FRAME_START = 0xFE
_FRAME_END = 0xEF
_CMD_RESET = 0x19
_CMD_FAN = 0x1B
_CMD_PUMP = 0x1C
_CMD_RGB = 0x1E
_CMD_FAN_LED = 0x33


class RGBMode(IntEnum):
    STATIC = 0x00
    BREATHE = 0x01
    RAINBOW = 0x02
    RAINBOW_BREATHE = 0x03


class PumpVoltage(IntEnum):
    V11 = 0x00
    V12 = 0x01
    V7 = 0x02
    V8 = 0x03


def _byte(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFF:
        raise ValueError(f"{name} must be an integer from 0 to 255")
    return value


def _percent(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 100:
        raise ValueError(f"{name} must be an integer from 0 to 100")
    return value


def _frame(command: int, enabled: bool, *arguments: int) -> bytes:
    payload = [_byte(value, "packet argument") for value in arguments]
    if len(payload) > 4:
        raise ValueError("a cooler frame supports at most four arguments")
    payload.extend([0x00] * (4 - len(payload)))
    return bytes([_FRAME_START, command, int(enabled), *payload, _FRAME_END])


def fan(speed_percent: int) -> bytes:
    return _frame(_CMD_FAN, True, _percent(speed_percent, "fan speed"))


def fan_off() -> bytes:
    return _frame(_CMD_FAN, False)


def pump(duty_percent: int = 60, voltage: PumpVoltage = PumpVoltage.V8) -> bytes:
    duty = _percent(duty_percent, "pump duty")
    try:
        selected_voltage = PumpVoltage(voltage)
    except ValueError as error:
        raise ValueError("unsupported pump voltage") from error
    return _frame(_CMD_PUMP, True, duty, int(selected_voltage))


def pump_off() -> bytes:
    return _frame(_CMD_PUMP, False)


def rgb(red: int, green: int, blue: int, mode: RGBMode = RGBMode.STATIC) -> bytes:
    try:
        selected_mode = RGBMode(mode)
    except ValueError as error:
        raise ValueError("unsupported RGB mode") from error
    return _frame(
        _CMD_RGB,
        True,
        _byte(red, "red"),
        _byte(green, "green"),
        _byte(blue, "blue"),
        int(selected_mode),
    )


def rgb_off() -> bytes:
    return _frame(_CMD_RGB, False)


def fan_led(red: int, green: int, blue: int, mode: RGBMode = RGBMode.STATIC) -> bytes:
    """Control the illuminated large fan on LCT22002 coolers."""
    try:
        selected_mode = RGBMode(mode)
    except ValueError as error:
        raise ValueError("unsupported RGB mode") from error
    return _frame(
        _CMD_FAN_LED,
        True,
        _byte(red, "red"),
        _byte(green, "green"),
        _byte(blue, "blue"),
        int(selected_mode),
    )


def fan_led_off() -> bytes:
    return _frame(_CMD_FAN_LED, False)


def reset() -> bytes:
    # This is the frame sent by TUXEDO Control Center before disconnecting.
    return bytes([_FRAME_START, _CMD_RESET, 0x00, 0x01, 0x00, 0x00, 0x00, _FRAME_END])


FIRMWARE_VERSION_REQUEST = bytes([0x73, 0x77])
