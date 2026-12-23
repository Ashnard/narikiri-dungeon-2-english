"""The English script: complete rows, safe control codes, text that fits, and writes that stay where text may go."""
import re
import struct
import unittest
from collections import Counter

from tools import build
from tools.check_rom import ROOT

import events  # tools/ is on sys.path once build is imported
import extract
import names
import script

FORMAT = re.compile(r"%[0-9]*[a-z]")


class ScriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = (ROOT / "rom/narikiri2.gba").read_bytes()
        cls.target, cls.log = build.build_image(cls.original, build.TRANSFORMS)
        cls.source, cls.english = script.load()

    def rows(self):
        for key, en in self.english.items():
            target, _, site = key.partition("@")
            row = self.source[target]
            yield key, row, en, script.lay_out([int(site, 16)] if site else row["sites"], en)

    def test_source_is_current(self):
        text = extract.source_text(extract.real_strings(self.original))
        self.assertEqual((ROOT / "script/source.tsv").read_text(encoding="utf-8"), text)

    def test_arguments_match_the_japanese(self):
        """A template must take the same arguments in the same order, or the game prints garbage or crashes."""
        control = {"%k", "%l", "%h", "%0t"}
        bad = []
        for key, row, en, _ in self.rows():
            jp = row["jp"].translate({0xFF05: "%"} | {0xFF41 + n: chr(97 + n) for n in range(26)}
                                     | {0xFF10 + n: chr(48 + n) for n in range(10)})
            kinds = lambda text: [code[-1] for code in FORMAT.findall(text) if code not in control]
            if script.consumer(row["sites"], row["jp"]) == "template" and kinds(jp) != kinds(en):
                bad.append((key, row["jp"], en))
        self.assertEqual(bad, [])

    def test_everything_fits(self):
        self.assertEqual([(key, use, text) for key, _, _, (use, text, fits) in self.rows() if not fits], [])

    def test_event_pages_fit(self):
        for key, _, _, (use, text, _) in self.rows():
            if use == "event":
                for page in re.split("@[PLK]", text.replace("@S ", " ").replace("@S", "")):
                    self.assertLessEqual(script.count_lines(page.split()), script.PAGE_LINES, (key, page))
                    self.assertTrue(script.fits_page(page.strip()), (key, page))
                    self.assertLessEqual(script.measure(page.strip().split("\n")[-1].split(" "))[1], script.ARROW, (key, page))

    def test_no_japanese_sentence_is_left_out_of_the_source(self):
        """A pointed-at string with kana that the extractor drops would stay Japanese in the game without a word."""
        known = script.HANDLED | set(self.source)
        inside = {at for key in known for at in range(int(key, 16), self.original.index(b"\0", int(key, 16)))}
        missed = [f"{row['target']:06x}" for row in extract.scan(self.original)
                  if row["kind"] == "full" and row["target"] not in inside and row["target"] % 4 == 0
                  and any(low <= site < high for site in row["sites"] for low, high in extract.SITE_RANGES)
                  and len(re.findall("[\u3041-\u3096\u30a1-\u30fa]", row["jp"])) >= 3]
        self.assertEqual(missed, [])

    def test_rescue_lines_fit_after_the_dots(self):
        """Five dots come one by one before the rescuer speaks, on the same line."""
        for key in ("305724", "305780", "3057f4", "305850", "3058bc", "305914", "305978"):
            use, text, _ = script.lay_out(self.source[key]["sites"], self.english[key])
            self.assertTrue(script.fits_page(". . . . . " + re.split("@[PLK]", text)[0]), key)

    def test_a_note_stays_with_its_word(self):
        self.assertEqual(script.lay_out_event("Okay! Then let's just say that's how it is♪"),
                         "Okay! Then let's just say that's how it\nis♪")

    def test_names_fit_the_speaker_box_and_the_battle_line(self):
        """Both have 9 cells; a speaker's number after a space would start over at the left edge."""
        monsters = {0x2BF4D4 + 0x34 * i for i in range(165)}
        for key, row, en, _ in self.rows():
            speaker = any(0x988D0 <= site < 0x98930 for site in row["sites"])
            if speaker or monsters & set(row["sites"]):
                self.assertLessEqual(names.cells(en), 9, (key, en))
            if speaker:
                self.assertNotRegex(en, r" \d", key)

    def test_places_bring_their_own_article(self):
        """Dialogue gets "the Dragon Maze" from the table and "the Prison" from asm/events.s, always inside a sentence."""
        dungeons, floors = [], []
        for key, row, en, _ in self.rows():
            dungeons += [en] * sum(0x375E28 <= site < 0x375E4C for site in row["sites"])
            floors += [en] * (0x36B65C - 0x400 <= int(key.partition("@")[0], 16) < 0x36B9F0 and len(en) < 40)
            self.assertNotRegex(en, r"(?i)\b(the|an?) @[DdFf]", key)
            self.assertNotRegex(en, r"(^|[.!?] |[.!?]?@[PKL])@[DdFf]", key)
        self.assertEqual(len(dungeons), 9)
        self.assertEqual([name for name in dungeons if not name.startswith("the ")], ["Hunter's Woods"])
        self.assertIn("Prison", floors)
        for name in dungeons + ["the " + floor for floor in floors]:
            self.assertLessEqual(script.width(name), script.TOKEN_WIDTHS["@F"], name)

    def test_text_goes_only_where_text_may_go(self):
        slots = script.merge(script.slot(self.original, int(key, 16)) for key in self.source)
        first = script.FONT + 32 * script.FIRST_KANJI
        slots = script.merge([*slots, (first, script.FONT + 32 * 3840)])
        sites = {site for row in self.source.values() for site in row["sites"]}
        for offset, old, data, by in self.log.entries:
            if by == "text.pointer":
                self.assertIn(offset, sites)
                self.assertEqual(old[3], 8)
            elif by.startswith("text."):
                self.assertTrue(any(low <= offset and offset + len(data) <= high for low, high in slots), by)

    def test_every_pointer_reaches_its_string(self):
        for key, row, _, (_, text, _) in self.rows():
            for site in [int(key.partition("@")[2], 16)] if "@" in key else row["sites"]:
                if "@" not in key and f"{key}@{site:x}" in self.english:
                    continue
                at = struct.unpack_from("<I", self.target, site)[0] - script.BASE
                data = script.encode(text, key)
                self.assertEqual(self.target[at:at + len(data)], data, key)

    def test_japanese_left_behind_is_intact(self):
        for key, row in self.source.items():
            if key not in self.english and not all(f"{key}@{site:x}" in self.english for site in row["sites"]):
                low = int(key, 16)
                high = self.original.index(b"\0", low) + 1
                self.assertEqual(self.target[low:high], self.original[low:high], key)

    def test_code_patches_stay_in_their_blocks(self):
        places = [events.BLOCK, events.NEAR, names.BLOCK, names.NEAR, (names.HOOK, names.HOOK + 4)]
        places.append((0x1DA64, 0x1DA9A))  # the code that wrote Quickie's name letter by letter
        places.append((events.BEAT, events.BEAT + 4))
        places += [(offset, offset + 24) for offset, *_ in events.PATCHES] + [(at, at + 1) for at in events.HONORIFICS]
        for offset, _, data, by in self.log.entries:
            if by.split(".")[0] in ("events", "names"):
                self.assertTrue(any(low <= offset and offset + len(data) <= high for low, high in places), by)

    def test_narrow_font(self):
        self.assertEqual(Counter(len(rows) for _, rows in names.glyphs().values()), {8: 95})
        self.assertEqual(names.cells("LV 10"), 5)
        self.assertLess(names.cells("Thunderbolt Swordsman"), 14)


if __name__ == "__main__":
    unittest.main()
