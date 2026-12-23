"""Repository-level invariants that hold before any ROM build exists."""
import hashlib
import unittest

from tools.check_rom import ROOT


class RepositoryTests(unittest.TestCase):
    def test_base_rom_matches_listing(self):
        lines = (ROOT / "rom.sha1").read_text(encoding="utf-8").splitlines()
        entries = [line.split(None, 1) for line in lines if line.strip() and not line.startswith("#")]
        self.assertTrue(entries, "rom.sha1 has no entries")
        for want, name in entries:
            path = ROOT / name.strip().lstrip("*")
            with open(path, "rb") as f:
                got = hashlib.file_digest(f, "sha1").hexdigest()
            self.assertEqual(got, want.lower(), name)

    def test_base_rom_header(self):
        rom = (ROOT / "rom/narikiri2.gba").read_bytes()
        self.assertEqual(len(rom), 8 * 1024 * 1024)
        self.assertEqual(rom[0xA0:0xAC].rstrip(b"\0"), b"NARIKIRI2")
        self.assertEqual(rom[0xAC:0xB0], b"AN9J")


if __name__ == "__main__":
    unittest.main()
