"""Let the GUI hand the single BLE link to and from the background service.

BLE allows only one connection at a time, so the GUI stops the systemd daemon
(`mechrevo-cooler.service`) while it holds the cooler and starts it again when it
is done. All calls degrade to a harmless no-op when systemd is missing, the unit
is not installed, or the session is not authorized to manage it.
"""

from __future__ import annotations

import asyncio
import logging
import shutil

LOGGER = logging.getLogger("mechrevo_cooler.servicectl")

SERVICE_UNIT = "mechrevo-cooler.service"


async def _systemctl(*args: str) -> int:
    systemctl = shutil.which("systemctl")
    if systemctl is None:
        return -1
    try:
        process = await asyncio.create_subprocess_exec(
            systemctl,
            *args,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await process.communicate()
    except Exception as error:  # e.g. systemctl removed mid-run
        LOGGER.debug("systemctl %s failed: %s", " ".join(args), error)
        return -1
    if process.returncode:
        LOGGER.debug(
            "systemctl %s -> %s: %s",
            " ".join(args),
            process.returncode,
            stderr.decode(errors="replace").strip(),
        )
    return process.returncode if process.returncode is not None else -1


async def is_installed() -> bool:
    return await _systemctl("cat", SERVICE_UNIT) == 0


async def is_active() -> bool:
    return await _systemctl("is-active", "--quiet", SERVICE_UNIT) == 0


async def pause() -> bool:
    """Stop the background service if it is running.

    Returns True only if it was active and has now been stopped.
    """
    if not await is_active():
        return False
    LOGGER.info("stopping %s so the GUI can use the cooler", SERVICE_UNIT)
    return await _systemctl("stop", SERVICE_UNIT) == 0


async def resume() -> bool:
    """Start the background service again if it is installed."""
    if not await is_installed():
        return False
    LOGGER.info("restarting %s", SERVICE_UNIT)
    return await _systemctl("start", SERVICE_UNIT) == 0
