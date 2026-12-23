"""GBA LZ77/RL codec roundtrips, including real blocks from the AN9J dump."""
import unittest

from tools import gba_compress as gc
from tools.check_rom import ROOT


class CompressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = (ROOT / "rom/narikiri2.gba").read_bytes()

    def test_synthetic_lz77_roundtrip(self):
        samples = [b"", b"A", b"ABABABABABABABABABAB", bytes(range(256)) * 3,
                   b"\x00" * 1000 + b"abcabcabcabc" + bytes(range(40))]
        for raw in samples:
            packed = gc.lz77_compress(raw)
            self.assertEqual(gc.lz77_decompress(packed), raw, raw[:16])

    def test_synthetic_rl_roundtrip(self):
        samples = [b"", b"A", b"AAA", b"AAAB", b"ABCD" * 5,
                   b"\x55" * 200 + b"xyz" + b"\x00" * 131 + b"end"]
        for raw in samples:
            packed = gc.rl_compress(raw)
            self.assertEqual(gc.rl_decompress(packed), raw, raw[:16])

    def test_real_rl_block_formation_selector(self):
        # Korean notes: 0x3AC1D8 is a 128-byte RL stream used for the formation selector.
        block = self.rom[0x3AC1D8:0x3AC1D8 + 133]
        self.assertEqual(block[:4], bytes((0x30, 0x80, 0, 0)))
        plain = gc.rl_decompress(block)
        self.assertEqual(len(plain), 128)
        self.assertEqual(plain[:12], bytes.fromhex("303303003333000033000000"))
        self.assertEqual(gc.rl_decompress(gc.rl_compress(plain)), plain)

    def test_rl_byte_oriented_semantics(self):
        # 0x02 -> 3 literal bytes; 0x82 -> repeat next byte 5 times.
        stream = bytes((0x30, 8, 0, 0, 0x02, 0x11, 0x22, 0x33, 0x82, 0xAA))
        expected = b"\x11\x22\x33" + b"\xaa" * 5
        self.assertEqual(gc.rl_decompress(stream), expected)
        packed = gc.rl_compress(expected)
        self.assertEqual(gc.rl_decompress(packed), expected)

    def test_rl_final_block_may_overshoot_by_three(self):
        # 1 literal + 4-byte repeat = 5 output bytes for a declared size of 2..5.
        stream = bytes((0x30, 2, 0, 0, 0x00, 0x7F, 0x81, 0x55))
        self.assertEqual(gc.rl_decompress(stream), b"\x7f\x55")

    def test_real_lz77_block(self):
        # 0x37B3D0 carries a 0x10 header with decompressed size 1280; find its end by decoding.
        block = self.rom[0x37B3D0:0x37B3D0 + 0x2000]
        plain = gc.lz77_decompress(block)
        self.assertEqual(len(plain), 1280)
        self.assertEqual(gc.lz77_decompress(gc.lz77_compress(plain)), plain)

    def test_unknown_header_rejected(self):
        with self.assertRaises(gc.CompressionError):
            gc.decompress(b"\x00\x01\x00\x00")
        with self.assertRaises(gc.HuffmanError):
            gc.decompress(b"\x20\x10\x00\x00")


if __name__ == "__main__":
    unittest.main()
