import unittest
from unittest import mock

from runbooks.paper_trading.alpaca_broker import (
    AlpacaBroker,
    alpaca_keys_present,
)

NO_KEYS = {
    "ALPACA_API_KEY": "",
    "ALPACA_SECRET_KEY": "",
    "APCA_API_KEY_ID": "",
    "APCA_API_SECRET_KEY": "",
}


class TestKeyDetection(unittest.TestCase):
    def test_absent_by_default(self):
        with mock.patch.dict("os.environ", NO_KEYS, clear=False):
            self.assertFalse(alpaca_keys_present())

    def test_runbook_style_keys(self):
        env = dict(NO_KEYS, ALPACA_API_KEY="PK1", ALPACA_SECRET_KEY="s")
        with mock.patch.dict("os.environ", env, clear=False):
            self.assertTrue(alpaca_keys_present())

    def test_alpaca_py_style_keys(self):
        env = dict(NO_KEYS, APCA_API_KEY_ID="PK1", APCA_API_SECRET_KEY="s")
        with mock.patch.dict("os.environ", env, clear=False):
            self.assertTrue(alpaca_keys_present())

    def test_key_without_secret_is_absent(self):
        env = dict(NO_KEYS, ALPACA_API_KEY="PK1")
        with mock.patch.dict("os.environ", env, clear=False):
            self.assertFalse(alpaca_keys_present())


class TestConstructor(unittest.TestCase):
    def test_missing_keys_raise_actionable_error(self):
        with mock.patch.dict("os.environ", NO_KEYS, clear=False):
            with self.assertRaises(RuntimeError) as ctx:
                AlpacaBroker()
        self.assertIn("runbooks/README.md", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
