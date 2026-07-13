import asyncio
import unittest

from mechrevo_cooler import service
from mechrevo_cooler.protocol import RGBMode


class ServiceDefaultsTests(unittest.TestCase):
    def test_defaults_match_app(self) -> None:
        self.assertEqual(service.DEFAULT_FAN_SPEED, 70)
        self.assertEqual(service.DEFAULT_RGB_MODE, RGBMode.RAINBOW_BREATHE)


class AcquireTests(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_discover = service.discover_coolers
        self._orig_select = service.select_cooler

    def tearDown(self) -> None:
        service.discover_coolers = self._orig_discover
        service.select_cooler = self._orig_select

    def test_returns_none_when_nothing_detected(self) -> None:
        async def fake_discover(timeout: float = 0.0):
            return []

        service.discover_coolers = fake_discover
        result = asyncio.run(service._acquire("DA:84:29:98:12:0F", 1.0))
        self.assertIsNone(result)

    def test_returns_detected_device(self) -> None:
        sentinel = object()

        async def fake_discover(timeout: float = 0.0):
            return [sentinel]

        service.discover_coolers = fake_discover
        service.select_cooler = lambda devices, address=None: sentinel
        result = asyncio.run(service._acquire("DA:84:29:98:12:0F", 1.0))
        self.assertIs(result, sentinel)


if __name__ == "__main__":
    unittest.main()
