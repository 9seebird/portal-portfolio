import importlib.util
from pathlib import Path
import stat
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "key_input", Path(__file__).resolve().parents[1] / "tools/set_openai_fallback_key.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


class KeyInputTests(unittest.TestCase):
    def test_private_atomic_file_and_invalid_input_preserves_existing_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "openai-api-key"
            value = "sk-test-" + "x" * 30
            helper.save_key(p, value)
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)
            self.assertEqual(p.read_text().strip(), value)
            with self.assertRaises(ValueError):
                helper.save_key(p, "invalid")
            self.assertEqual(p.read_text().strip(), value)


if __name__ == "__main__":
    unittest.main()
