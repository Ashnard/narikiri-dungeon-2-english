"""The BPS writer and reader agree, and the reader refuses wrong input."""
import random
import unittest

from tools import bps


class BpsTests(unittest.TestCase):
    def setUp(self):
        rng = random.Random(2)
        self.source = rng.randbytes(5000)
        target = bytearray(self.source)
        target[100:103] = b"abc"  # new data
        target[1000:1300] = bytes(300)  # a run of one byte
        target[2000:2400] = self.source[3000:3400]  # moved data
        target[-1] ^= 1
        self.target = bytes(target)

    def test_round_trip(self):
        for target in (self.source, self.target, self.target[:1200], self.target + b"tail" * 9, b""):
            self.assertEqual(bps.apply(self.source, bps.make(self.source, target)), target)

    def test_moved_data_is_not_carried(self):
        patch = bps.make(self.source, self.target)
        self.assertNotIn(self.source[3100:3132], patch)
        self.assertLess(len(patch), 100)

    def test_known_numbers(self):
        self.assertEqual([bps.pack(n) for n in (0, 127, 128)], [b"\x80", b"\xff", b"\x00\x80"])

    def test_wrong_input_is_refused(self):
        patch = bps.make(self.source, self.target)
        with self.assertRaises(ValueError):
            bps.apply(self.source[::-1], patch)
        with self.assertRaises(ValueError):
            bps.apply(self.source, patch[:50] + b"?" + patch[51:])


if __name__ == "__main__":
    unittest.main()
