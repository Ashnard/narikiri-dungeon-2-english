"""Battle voice clips and the subtitle test build."""
import unittest

from tools import build
from tools.check_rom import ROOT

import qol  # tools/ is on sys.path once build is imported
import subtitles
from voices import Voices


class SubtitleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "rom/narikiri2.gba").read_bytes()
        cls.voices = Voices(cls.source)

    def clip(self, sound):
        return self.voices.sounds[sound]

    def test_clips(self):
        self.assertEqual((len(self.voices.clips), len(self.voices.sounds)), (263, 271))
        for clip in self.voices.clips:
            self.assertLess(clip + 16 + self.voices.u32(clip + 12), len(self.source))

    def test_label_seen_in_the_game(self):  # this clip played as Cress used this arte
        self.assertEqual(self.voices.speakers(self.clip(657)), ["Cress"])
        self.assertEqual(self.voices.artes(self.clip(657)), ["Sword Rain"])

    def test_not_in_the_patches(self):
        for transforms in (build.TRANSFORMS, build.QOL_TRANSFORMS):
            self.assertNotIn(subtitles.apply, transforms)
        self.assertGreaterEqual(subtitles.BLOCK[0], qol.BLOCK[1])

    def test_records(self):
        data = subtitles.records(self.voices, {657: "Hello!"})
        self.assertEqual(int.from_bytes(data[:2], "little"), 657)
        text = int.from_bytes(data[2:4], "little")
        self.assertEqual(data[text:text + 7], b"Hello!\0")
        self.assertEqual(data[subtitles.RECORD:subtitles.RECORD + 2], b"\0\0")
        with self.assertRaises(ValueError):
            subtitles.records(self.voices, {657: "This line is much too long to be shown under an arte name"})


if __name__ == "__main__":
    unittest.main()
