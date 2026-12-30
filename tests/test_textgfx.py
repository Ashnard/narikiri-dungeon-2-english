"""Redrawn text graphics: sources are complete, everything fits its slot, and nothing else in the ROM moves."""
import struct
import unittest

from tools import build
from tools.check_rom import ROOT

import textgfx  # tools/ is on sys.path once build is imported
from gba_compress import LZ77, compress, decompress
from resources import read_resource


class TextGraphicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "rom/narikiri2.gba").read_bytes()
        cls.target, cls.log = build.build_image(cls.source, build.TRANSFORMS)

    def resource(self, rom, table, index):
        start = table + struct.unpack_from("<I", rom, table + 4 + 4 * index)[0]
        return decompress(rom[start:start + 0x8000])

    def test_labels_are_unique_and_drawable(self):
        rows = textgfx.load_labels()
        keys = [(kind, key) for kind, key, _, _ in rows]
        self.assertEqual(len(keys), len(set(keys)))
        for kind, key, jp, en in rows:
            self.assertTrue(jp, (kind, key))
            self.assertTrue(en.isascii(), (kind, key))

    def test_writes_stay_inside_known_graphics_and_fonts(self):
        allowed = [(0x0CA3F4, 0x0CABC4), (0x0CADA4, 0x0CAE64),  # small font, ASCII map
                   (0x15B8, 0x16DC), (0x1710, 0x1724), (0x7FC000, 0x800000),  # variable-width text
                   (0x2C23B8, 0x2C2480), (0x3768F8, 0x3800B4), (0x380AC4, 0x380D34), (0x380F08, 0x389000),
                   (0x3A728C, 0x3A7428), (0x3A7ADC, 0x3AD8F0), (0x3AFF88, 0x3B0008), (0x6D7CBC, 0x6D83BC)]
        allowed.append((0x71FDD0, 0x721CF2))
        allowed.extend((a, a + 1) for a in (0x25F56, 0x25F76, 0x25F98, 0x25F68, 0x25F8A, 0x25FAA))
        for offset, _, data, by in self.log.entries:
            if by.split(".")[0] in ("events", "names", "text"):
                continue  # tests/test_script.py
            self.assertTrue(any(low <= offset and offset + len(data) <= high for low, high in allowed),
                            f"{by} at 0x{offset:X}")

    def test_lens_has_coloured_icons_with_clear_spacing_and_preserves_other_tiles(self):
        old, new = (decompress(r[0x71FDD0:0x721CF2]) for r in (self.source, self.target))
        self.assertEqual(old[:187 * 64], new[:187 * 64])
        self.assertEqual(old[195 * 64:], new[195 * 64:])
        art = textgfx.load_pictures(textgfx.SOURCES / "lens.txt")
        order = ("elemental", "dark", "light", "lightning", "earth", "water", "wind", "fire")
        for i, name in enumerate(order, 187):
            icon = new[i * 64:(i + 1) * 64]
            self.assertEqual(icon[-8:], b"\xa1" * 8, name)
            self.assertEqual(icon[7::8], b"\xa1" * 8, name)
            for y, row in enumerate(art[name]):
                self.assertEqual(icon[y*8:y*8+7], bytes(textgfx.LENS_COLOURS[c] for c in row), name)

    def test_book_icons_preserve_rims_and_transparency(self):
        art = textgfx.load_pictures(textgfx.SOURCES / "icons.txt")
        for kind, key, _, name in textgfx.load_labels():
            if kind != "medal":
                continue
            index = int(key)
            old, new = (textgfx.read_sprites(self.resource(rom, textgfx.MENU, index), [(0, 0, 32, 32, 0)], (32, 32))
                        for rom in (self.source, self.target))
            palette = dict(zip(".+#", textgfx.MEDAL_COLOURS[index]))
            for y in range(32):
                for x in range(32):
                    if not old[y][x] or x >= 23 or y >= 23 or x == 0 or y == 0 or not all(
                            (old[y-1][x], old[y+1][x], old[y][x-1], old[y][x+1])):
                        self.assertEqual(new[y][x], old[y][x], (name, x, y))
                    elif 4 <= x < 20 and 4 <= y < 20:
                        self.assertEqual(new[y][x], palette[art[name][y-4][x-4]], (name, x, y))

    def test_every_other_resource_is_unchanged(self):
        replaced = {int(by.split(".")[1], 16): set() for *_, by in self.log.entries
                    if by.split(".")[1] in ("3768F8", "380F08", "3A7ADC")}
        for *_, by in self.log.entries:
            parts = by.split(".")
            if parts[1] in ("3768F8", "380F08", "3A7ADC"):
                replaced[int(parts[1], 16)].add(int(parts[2]))
        self.assertEqual(len(replaced), 3)
        for table, changed in replaced.items():
            for index, entry in enumerate(textgfx.Archive(self.source, table).entries):
                if index in changed:
                    continue
                # Compared decoded: the last entry's range runs on into unrelated data (title 19: the label frames).
                old, new = (read_resource(rom, entry["start"], entry["end"])["data"] for rom in (self.source, self.target))
                self.assertEqual(new, old, f"0x{table:X}:{index}")

    def test_replaced_resources_decode_to_the_original_size(self):
        for table, skip in ((textgfx.TITLE, ()), (textgfx.MAP, textgfx.PLACE_IDS), (textgfx.MENU, ())):
            archive = textgfx.Archive(self.source, table)
            for index, entry in enumerate(archive.entries):
                if index in skip or self.source[entry["start"]] not in (0x10, 0x30):
                    continue
                self.assertEqual(len(self.resource(self.target, table, index)), len(archive.read(index)), (table, index))

    def test_title_keeps_the_original_art_around_the_lettering(self):
        old, new = (self.resource(rom, textgfx.TITLE, 9) for rom in (self.source, self.target))
        areas = ((textgfx.LOGO_LETTERS, 167, 32, 192, 96), (textgfx.LOGO_EMBLEM, 60, 0, 124, 20),  # the 2, the petals
                 (textgfx.LOGO_EMBLEM, 80, 97, 92, 104), (textgfx.LOGO_RIBBON, 17, 12, 24, 44),
                 (textgfx.LOGO_RIBBON, 157, 12, 163, 45))
        for pieces, x0, y0, x1, y1 in areas:
            before, after = (textgfx.read_sprites(raw, pieces, textgfx.LOGO_SIZE) for raw in (old, new))
            for y in range(y0, y1):
                self.assertEqual(after[y][x0:x1], before[y][x0:x1], (x0, y))
        old, new = (textgfx.read_sprites(self.resource(rom, textgfx.TITLE, 16), textgfx.COPYRIGHT, (224, 32))
                    for rom in (self.source, self.target))
        self.assertEqual(new[21:], old[21:])

    def test_menu_maps_use_only_loaded_tiles_and_keep_panels(self):
        for index in textgfx.SCREENS:
            old = struct.unpack("<640H", self.resource(self.source, textgfx.MENU, index))
            new = struct.unpack("<640H", self.resource(self.target, textgfx.MENU, index))
            for before, after in zip(old, new):
                self.assertEqual(before & 0xFC00, after & 0xFC00)  # palette and flips
                self.assertTrue(after & 0x3FF < 640 or before == after)

    def test_place_labels_draw_only_their_own_tiles(self):
        for row in range(3, 25):
            frame, index, *rest = struct.unpack_from("<I4b", self.target, textgfx.PLACE_TABLE + 8 * row)
            self.assertEqual(rest, [-1, -1, -1])
            layout = struct.unpack_from("<I", self.target, frame - 0x08000000 + 4)[0] - 0x08000000
            count = struct.unpack_from("<I", self.target, layout)[0]
            widths = {shape: width for width, shape in textgfx.PLACE_SHAPES.items()}
            right = 0
            for piece in range(count):
                x, y, shape, tile, flags = struct.unpack_from("<bbHHH", self.target, layout + 4 + 8 * piece)
                self.assertEqual((x, y, tile, flags), (right, 0, right // 4, 0))
                right += widths[shape]
            self.assertLessEqual(right, 128)  # stays clear of the INFO box at x=160
            self.assertEqual(len(self.resource(self.target, textgfx.MAP, index)), right // 4 * 32)

    def test_lz77_is_safe_for_vram(self):
        raw = bytes(4096) + bytes(range(256)) * 4
        packed = compress(raw, LZ77)
        self.assertEqual(decompress(packed), raw)
        pos, size = 4, 0
        while size < len(raw):
            flags = packed[pos]
            pos += 1
            for bit in range(7, -1, -1):
                if size >= len(raw):
                    break
                if flags >> bit & 1:
                    token = packed[pos] << 8 | packed[pos + 1]
                    self.assertGreaterEqual((token & 0xFFF) + 1, 2)
                    pos, size = pos + 2, size + (token >> 12) + 3
                else:
                    pos, size = pos + 1, size + 1

    def test_credits_glyphs_are_untouched(self):
        old = decompress(self.source[slice(*textgfx.SMALL_FONT)])
        new = decompress(self.target[slice(*textgfx.SMALL_FONT)])
        changed = {tile for tile in range(256) if old[tile * 32:tile * 32 + 32] != new[tile * 32:tile * 32 + 32]}
        self.assertLessEqual(changed, set(range(0x51, 0x6B)) | set(range(0xF8, 0x100)))
        for number in range(191):  # the staff roll must not use a redrawn letter
            at = struct.unpack_from("<I", self.source, 0x7F9608 + 4 * number)[0] - 0x08000000
            line = self.source[at:self.source.index(b"\0", at)]
            self.assertFalse({byte - 0x10 for byte in line} & changed, line)


if __name__ == "__main__":
    unittest.main()
