import json
import tempfile
import unittest
from pathlib import Path

from scripts.restore_history import NAMES, restore_history


def sample(stamp, marker):
    return json.dumps({"generated_at_iso": stamp, "papers": [{"id": marker}]}).encode()


class RestoreHistoryTest(unittest.TestCase):
    def test_choose_latest_complete_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache = root / "cache"
            cache.mkdir()
            for name in NAMES:
                (cache / name).write_bytes(sample("2026-05-01T00:00:00+00:00", "old"))
            source = restore_history(
                cache, root / "web",
                pages_reader=lambda name: sample("2026-05-02T00:00:00+00:00", "new"),
            )
            self.assertEqual(source, "pages")
            for name in NAMES:
                self.assertEqual(json.loads((root / "web" / name).read_bytes())["papers"][0]["id"], "new")

    def test_inconsistent_pages_falls_back_to_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cache = root / "cache"
            cache.mkdir()
            for name in NAMES:
                (cache / name).write_bytes(sample("2026-05-01T00:00:00+00:00", "old"))
            source = restore_history(
                cache, root / "web",
                pages_reader=lambda name: sample(
                    "2026-05-02T00:00:00+00:00" if name == NAMES[0] else "2026-05-03T00:00:00+00:00",
                    "inconsistent",
                ),
            )
            self.assertEqual(source, "cache")

    def test_missing_snapshots_refuse_to_touch_seed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "web"
            output.mkdir()
            for name in NAMES:
                (output / name).write_bytes(b"seed")
            def missing(name):
                raise OSError("unavailable")
            with self.assertRaisesRegex(RuntimeError, "No valid historical snapshot"):
                restore_history(root / "cache", output, pages_reader=missing)
            self.assertEqual((output / NAMES[0]).read_bytes(), b"seed")
            self.assertIsNone(restore_history(
                root / "cache", output, allow_missing=True, pages_reader=missing,
            ))


if __name__ == "__main__":
    unittest.main()
