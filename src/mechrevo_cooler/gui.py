"""Small Tk GUI for connecting to and controlling the cooler."""

from __future__ import annotations

import asyncio
import queue
import signal
import threading
import tkinter as tk
from collections.abc import Awaitable, Callable
from concurrent.futures import Future
from tkinter import colorchooser, messagebox, ttk
from typing import Any

from . import servicectl
from .device import CoolerDevice
from .protocol import RGBMode
from .scanner import discover_coolers, select_cooler

DEFAULT_ADDRESS = "DA:84:29:98:12:0F"


class AsyncWorker:
    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self._run, name="cooler-ble", daemon=True)
        self.thread.start()

    def _run(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def submit(self, awaitable: Awaitable[Any]) -> Future[Any]:
        return asyncio.run_coroutine_threadsafe(awaitable, self.loop)

    def stop(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(timeout=2)


class CoolerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Mechrevo Water Cooler")
        self.root.resizable(False, False)
        self.worker = AsyncWorker()
        self.device: CoolerDevice | None = None
        self.events: queue.SimpleQueue[tuple[str, Any]] = queue.SimpleQueue()
        self.closing = False

        self.status = tk.StringVar(value="Starting Bluetooth scan…")
        self.address = tk.StringVar(value=DEFAULT_ADDRESS)
        self.fan_speed = tk.IntVar(value=70)
        self.rgb_mode = tk.StringVar(value="Rainbow breathe")
        self.rgb = (255, 0, 0)
        self.fan_rgb_mode = tk.StringVar(value="Rainbow breathe")
        self.fan_rgb = (255, 0, 0)

        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(100, self._drain_events)
        self.connect()

    def _build(self) -> None:
        frame = ttk.Frame(self.root, padding=18)
        frame.grid()

        ttk.Label(frame, text="TongFang LCT22002", font=("TkDefaultFont", 15, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 12)
        )
        ttk.Label(frame, textvariable=self.status).grid(row=1, column=0, columnspan=3, sticky="w")
        ttk.Label(frame, text="Bluetooth address").grid(row=2, column=0, sticky="w", pady=(12, 4))
        self.address_entry = ttk.Entry(frame, textvariable=self.address, width=22)
        self.address_entry.grid(row=2, column=1, columnspan=2, sticky="ew", pady=(12, 4))

        self.connect_button = ttk.Button(frame, text="Connect", command=self.connect)
        self.connect_button.grid(row=3, column=0, sticky="ew", pady=(4, 16))
        self.disconnect_button = ttk.Button(frame, text="Disconnect", command=self.disconnect, state="disabled")
        self.disconnect_button.grid(row=3, column=1, columnspan=2, sticky="ew", pady=(4, 16))

        ttk.Separator(frame).grid(row=4, column=0, columnspan=3, sticky="ew", pady=(0, 14))
        ttk.Label(frame, text="Fan speed").grid(row=5, column=0, sticky="w")
        self.fan_scale = ttk.Scale(
            frame,
            from_=0,
            to=100,
            variable=self.fan_speed,
            command=lambda _value: self.fan_value.configure(text=f"{self.fan_speed.get()}%"),
        )
        self.fan_scale.grid(row=5, column=1, sticky="ew", padx=8)
        self.fan_value = ttk.Label(frame, text="70%", width=5)
        self.fan_value.grid(row=5, column=2)
        self.fan_apply = ttk.Button(frame, text="Apply fan speed", command=self.apply_fan, state="disabled")
        self.fan_apply.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(8, 16))

        ttk.Label(frame, text="Side light mode").grid(row=7, column=0, sticky="w")
        self.mode_box = ttk.Combobox(
            frame,
            textvariable=self.rgb_mode,
            values=("Static", "Breathe", "Rainbow", "Rainbow breathe"),
            state="readonly",
            width=18,
        )
        self.mode_box.grid(row=7, column=1, columnspan=2, sticky="ew")
        self.color_button = ttk.Button(
            frame,
            text="Side color",
            command=lambda: self.choose_color("side"),
            state="disabled",
        )
        self.color_button.grid(row=8, column=0, sticky="ew", pady=(8, 0))
        self.rgb_apply = ttk.Button(frame, text="Apply side", command=self.apply_rgb, state="disabled")
        self.rgb_apply.grid(row=8, column=1, sticky="ew", pady=(8, 0), padx=8)
        self.rgb_off = ttk.Button(frame, text="Side off", command=self.turn_rgb_off, state="disabled")
        self.rgb_off.grid(row=8, column=2, sticky="ew", pady=(8, 0))

        ttk.Separator(frame).grid(row=9, column=0, columnspan=3, sticky="ew", pady=(16, 14))
        ttk.Label(frame, text="Big fan LED mode").grid(row=10, column=0, sticky="w")
        self.fan_mode_box = ttk.Combobox(
            frame,
            textvariable=self.fan_rgb_mode,
            values=("Static", "Breathe", "Rainbow", "Rainbow breathe"),
            state="readonly",
            width=18,
        )
        self.fan_mode_box.grid(row=10, column=1, columnspan=2, sticky="ew")
        self.fan_color_button = ttk.Button(
            frame,
            text="Fan color",
            command=lambda: self.choose_color("fan"),
            state="disabled",
        )
        self.fan_color_button.grid(row=11, column=0, sticky="ew", pady=(8, 0))
        self.fan_rgb_apply = ttk.Button(
            frame,
            text="Apply fan LEDs",
            command=self.apply_fan_rgb,
            state="disabled",
        )
        self.fan_rgb_apply.grid(row=11, column=1, sticky="ew", pady=(8, 0), padx=8)
        self.fan_rgb_off = ttk.Button(
            frame,
            text="Fan LEDs off",
            command=self.turn_fan_rgb_off,
            state="disabled",
        )
        self.fan_rgb_off.grid(row=11, column=2, sticky="ew", pady=(8, 0))

        frame.columnconfigure(1, weight=1)

    def _run(
        self,
        operation: Awaitable[Any],
        success: str,
        callback: Callable[[Any], None] | None = None,
        *,
        connection_error: bool = False,
    ) -> None:
        future = self.worker.submit(operation)

        def complete(done: Future[Any]) -> None:
            try:
                result = done.result()
                self.events.put(("success", (success, callback, result)))
            except Exception as error:
                self.events.put(("error", (error, connection_error)))

        future.add_done_callback(complete)

    def _drain_events(self) -> None:
        while True:
            try:
                kind, payload = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "success":
                status, callback, result = payload
                self.status.set(status)
                if callback is not None:
                    callback(result)
            elif kind == "disconnected":
                self.status.set("Disconnected")
                self._set_connected(False)
                self._resume_service()
            elif kind == "error":
                error, connection_error = payload
                self.status.set(f"Error: {error}")
                if connection_error:
                    self._set_connected(False)
                    self._resume_service()
                if not self.closing:
                    messagebox.showerror("Cooler error", str(error))
        if not self.closing:
            self.root.after(100, self._drain_events)

    async def _connect(self, requested_address: str | None, fan_speed: int) -> tuple[str, str]:
        # Hand the single BLE link over from the background daemon, if it is running.
        if await servicectl.pause():
            self.events.put(("success", ("Stopped background service", None, None)))
        self.events.put(("success", ("Scanning for LCT22002…", None, None)))
        devices = await discover_coolers(timeout=6)
        selected = select_cooler(devices, requested_address)
        if selected is None and devices:
            # Prefer a freshly advertised supported device if its random address changed.
            selected = select_cooler(devices)
        if selected is None and requested_address is not None:
            # Known BlueZ addresses can be connected directly even if one scan misses an advertisement.
            target: Any = requested_address
            display_name = "CoolingSystem LCT22002"
        elif selected is None:
            raise RuntimeError("No LCT21001/LCT22002 advertisement found")
        else:
            target = selected
            display_name = selected.name or "LCT cooler"
            requested_address = selected.address

        self.device = CoolerDevice(target)
        self.device.on_disconnect(lambda: self.events.put(("disconnected", None)))
        await self.device.connect()
        await self.device.initialize(fan_speed)
        return display_name, requested_address or ""

    def connect(self) -> None:
        if self.device and self.device.is_connected:
            return
        requested_address = self.address.get().strip() or None
        fan_speed = self.fan_speed.get()
        self.status.set("Connecting…")
        self.connect_button.configure(state="disabled")
        self._run(
            self._connect(requested_address, fan_speed),
            "Connected",
            self._connected,
            connection_error=True,
        )

    def _connected(self, result: tuple[str, str]) -> None:
        name, address = result
        self.address.set(address)
        self.status.set(f"Connected to {name}")
        self._set_connected(True)

    def disconnect(self) -> None:
        if self.device is None:
            return
        self.status.set("Disconnecting…")
        self._set_controls("disabled")
        self._run(self._disconnect_and_resume(), "Disconnected", lambda _result: self._set_connected(False))

    async def _disconnect_and_resume(self) -> None:
        if self.device is not None:
            await self.device.disconnect()
        # Hand the cooler back to the background daemon so it reconnects.
        await servicectl.resume()

    def _resume_service(self) -> None:
        # Fire-and-forget; servicectl swallows its own errors. close() handles
        # the shutdown case synchronously, so skip once we are tearing down.
        if self.closing:
            return
        self.worker.submit(servicectl.resume())

    def apply_fan(self) -> None:
        if self.device is not None:
            speed = self.fan_speed.get()
            self._run(self.device.set_fan(speed), f"Fan set to {speed}%")

    def choose_color(self, zone: str) -> None:
        current = self.fan_rgb if zone == "fan" else self.rgb
        _, rgb = colorchooser.askcolor(color=self._rgb_hex(current), title="Cooler RGB color")
        if rgb:
            selected = tuple(int(value) for value in rgb)
            if zone == "fan":
                self.fan_rgb = selected
            else:
                self.rgb = selected

    def apply_rgb(self) -> None:
        if self.device is None:
            return
        modes = {
            "Static": RGBMode.STATIC,
            "Breathe": RGBMode.BREATHE,
            "Rainbow": RGBMode.RAINBOW,
            "Rainbow breathe": RGBMode.RAINBOW_BREATHE,
        }
        red, green, blue = self.rgb
        self._run(self.device.set_rgb(red, green, blue, modes[self.rgb_mode.get()]), "RGB updated")

    def turn_rgb_off(self) -> None:
        if self.device is not None:
            self._run(self.device.rgb_off(), "RGB off")

    def apply_fan_rgb(self) -> None:
        if self.device is None:
            return
        modes = {
            "Static": RGBMode.STATIC,
            "Breathe": RGBMode.BREATHE,
            "Rainbow": RGBMode.RAINBOW,
            "Rainbow breathe": RGBMode.RAINBOW_BREATHE,
        }
        red, green, blue = self.fan_rgb
        self._run(
            self.device.set_fan_led(red, green, blue, modes[self.fan_rgb_mode.get()]),
            "Big fan LEDs updated",
        )

    def turn_fan_rgb_off(self) -> None:
        if self.device is not None:
            self._run(self.device.fan_led_off(), "Big fan LEDs off")

    @staticmethod
    def _rgb_hex(rgb: tuple[int, int, int]) -> str:
        return "#{:02x}{:02x}{:02x}".format(*rgb)

    def _set_connected(self, connected: bool) -> None:
        self.connect_button.configure(state="disabled" if connected else "normal")
        self.disconnect_button.configure(state="normal" if connected else "disabled")
        self.address_entry.configure(state="disabled" if connected else "normal")
        self._set_controls("normal" if connected else "disabled")

    def _set_controls(self, state: str) -> None:
        self.fan_apply.configure(state=state)
        self.color_button.configure(state=state)
        self.rgb_apply.configure(state=state)
        self.rgb_off.configure(state=state)
        self.fan_color_button.configure(state=state)
        self.fan_rgb_apply.configure(state=state)
        self.fan_rgb_off.configure(state=state)

    def close(self) -> None:
        if self.closing:
            return
        self.closing = True
        self.status.set("Disconnecting…")
        if self.device is not None:
            try:
                self.worker.submit(self.device.disconnect()).result(timeout=4)
            except Exception:
                pass
        # Hand the cooler back to the background daemon before shutting down.
        try:
            self.worker.submit(servicectl.resume()).result(timeout=6)
        except Exception:
            pass
        self.worker.stop()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    app = CoolerApp(root)
    for signal_number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signal_number, lambda _signum, _frame: root.after(0, app.close))
    try:
        root.mainloop()
    finally:
        if not app.closing:
            app.close()


if __name__ == "__main__":
    main()
