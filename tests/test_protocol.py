import unittest

from mechrevo_cooler import protocol


class ProtocolTests(unittest.TestCase):
    def test_fan_packets(self) -> None:
        self.assertEqual(protocol.fan(50), bytes.fromhex("fe 1b 01 32 00 00 00 ef"))
        self.assertEqual(protocol.fan_off(), bytes.fromhex("fe 1b 00 00 00 00 00 ef"))

    def test_pump_packets(self) -> None:
        self.assertEqual(protocol.pump(), bytes.fromhex("fe 1c 01 3c 03 00 00 ef"))
        self.assertEqual(
            protocol.pump(100, protocol.PumpVoltage.V12),
            bytes.fromhex("fe 1c 01 64 01 00 00 ef"),
        )
        self.assertEqual(protocol.pump_off(), bytes.fromhex("fe 1c 00 00 00 00 00 ef"))

    def test_rgb_packets(self) -> None:
        self.assertEqual(protocol.rgb(255, 0, 16), bytes.fromhex("fe 1e 01 ff 00 10 00 ef"))
        self.assertEqual(
            protocol.rgb(1, 2, 3, protocol.RGBMode.RAINBOW),
            bytes.fromhex("fe 1e 01 01 02 03 02 ef"),
        )
        self.assertEqual(protocol.rgb_off(), bytes.fromhex("fe 1e 00 00 00 00 00 ef"))

    def test_fan_led_packets(self) -> None:
        self.assertEqual(
            protocol.fan_led(1, 2, 3, protocol.RGBMode.RAINBOW),
            bytes.fromhex("fe 33 01 01 02 03 02 ef"),
        )
        self.assertEqual(protocol.fan_led_off(), bytes.fromhex("fe 33 00 00 00 00 00 ef"))

    def test_reset_packet(self) -> None:
        self.assertEqual(protocol.reset(), bytes.fromhex("fe 19 00 01 00 00 00 ef"))

    def test_invalid_percent(self) -> None:
        for value in (-1, 101):
            with self.subTest(value=value), self.assertRaises(ValueError):
                protocol.fan(value)


if __name__ == "__main__":
    unittest.main()
