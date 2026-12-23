"""Phase 3 identity build and logged-write infrastructure checks."""
import tempfile
import unittest
from pathlib import Path

from tools import bps, build
from tools.check_rom import ROOT
from tools.writes import WriteLog


class IdentityBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "rom/narikiri2.gba").read_bytes()

    def test_empty_transform_is_byte_identical(self):
        target, log = build.build_image(self.source)
        self.assertEqual(len(target), 8 * 1024 * 1024)
        self.assertEqual(target, self.source)
        self.assertEqual(log.entries, [])
        self.assertEqual(log.log_text(), "")

    def test_outputs_and_bps_identity(self):
        target, log = build.build_image(self.source)
        with tempfile.TemporaryDirectory() as tmp:
            rom_path, patch_path = build.write_outputs(self.source, target, log, Path(tmp))
            self.assertEqual(rom_path.read_bytes(), self.source)
            patch = patch_path.read_bytes()
            self.assertEqual(bps.apply(self.source, patch), self.source)
            self.assertEqual((Path(tmp) / "writes.txt").read_text(encoding="utf-8"), "")

    def test_write_log_guards(self):
        original = bytes(range(16))
        rom = bytearray(original)
        log = WriteLog(original)
        log.put(rom, 4, b"ABCD", "test", assert_orig=bytes(range(4, 8)))
        self.assertEqual(rom[4:8], b"ABCD")
        self.assertIn("000004 04050607 41424344 test", log.log_text())
        with self.assertRaises(ValueError):
            log.put(rom, 6, b"XY", "overlap")
        with self.assertRaises(ValueError):
            log.put(rom, 0, b"Z", "wrong", assert_orig=b"A")
        with self.assertRaises(ValueError):
            log.put(rom, 15, b"XY", "outside")
        # A no-op write is ignored.
        log.put(rom, 0, original[0:1], "noop")
        self.assertEqual(len(log.entries), 1)

    def test_transform_write_is_logged_and_size_preserved(self):
        source = bytes(8 * 1024 * 1024)

        def transform(rom, log):
            log.put(rom, 2, b"hi", "demo")

        target, log = build.build_image(source, [transform])
        self.assertEqual(len(target), 8 * 1024 * 1024)
        self.assertEqual(target[2:4], b"hi")
        self.assertEqual(log.log_text().splitlines()[0], "000002 0000 6869 demo")


if __name__ == "__main__":
    unittest.main()
