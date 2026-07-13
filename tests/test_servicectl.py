import asyncio
import unittest

from mechrevo_cooler import servicectl


class ServicectlNoSystemctlTests(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_which = servicectl.shutil.which
        servicectl.shutil.which = lambda _name: None

    def tearDown(self) -> None:
        servicectl.shutil.which = self._orig_which

    def test_pause_is_noop_without_systemctl(self) -> None:
        self.assertFalse(asyncio.run(servicectl.pause()))

    def test_resume_is_noop_without_systemctl(self) -> None:
        self.assertFalse(asyncio.run(servicectl.resume()))


if __name__ == "__main__":
    unittest.main()
