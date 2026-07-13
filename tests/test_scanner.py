import unittest

from mechrevo_cooler.scanner import is_supported_name


class ScannerTests(unittest.TestCase):
    def test_supported_names(self) -> None:
        self.assertTrue(is_supported_name("CoolingSystem LCT22002"))
        self.assertTrue(is_supported_name("lct21001"))
        self.assertFalse(is_supported_name("CoolingSystem"))
        self.assertFalse(is_supported_name(None))


if __name__ == "__main__":
    unittest.main()
