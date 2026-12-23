"""Render every redrawn text graphic from a built ROM, without an emulator (needs Pillow).

    python -X utf8 tools/preview_gfx.py [ROM] [--out work/gfx/preview]

Writes labels.png (sprites, assembled from their frames), screens.png (menu tilemaps) and battle.png. Run it on
rom/narikiri2.gba as well to compare with the Japanese originals.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from gba_compress import decompress  # noqa: E402

TITLE, MAP, MENU = 0x3768F8, 0x380F08, 0x3A7ADC
SHAPES = {0: (8, 8), 1: (16, 16), 2: (32, 32), 4: (16, 8), 5: (32, 8), 6: (32, 16), 8: (8, 16)}
GREY = [tuple([20 + 15 * i] * 3) for i in range(16)]


class Rom:
    def __init__(self, path: Path):
        self.data = path.read_bytes()

    def word(self, at: int) -> int:
        return struct.unpack_from("<I", self.data, at)[0]

    def resource(self, table: int, index: int) -> bytes:
        return decompress(self.data[table + self.word(table + 4 + 4 * index):][:0x3000])

    def palette(self, at: int, count: int):
        words = struct.unpack_from(f"<{count}H", self.data, at)
        return [tuple((word >> bit & 31) * 255 // 31 for bit in (0, 5, 10)) for word in words]

    def pieces(self, frame: int):
        layout = self.word(frame + 4) & 0x1FFFFFF
        return [struct.unpack_from("<bbHHH", self.data, layout + 4 + 8 * n) for n in range(self.word(layout))]


def tile(image, data, index, x, y, colours, back=None):
    for i in range(64):
        value = data[index * 32 + i // 2] >> 4 * (i & 1) & 15
        if value or back:
            image.putpixel((x + i % 8, y + i // 8), colours[value])


def sprite(rom, frame, data, colours):
    parts = [(x, y, *SHAPES[shape & 255], at) for x, y, shape, at, _ in rom.pieces(frame)]
    left, top = min(p[0] for p in parts), min(p[1] for p in parts)
    image = Image.new("RGB", (max(p[0] + p[2] for p in parts) - left, max(p[1] + p[3] for p in parts) - top), (40, 90, 60))
    for x, y, width, height, at in reversed(parts):
        for n in range(width * height // 64):
            if (at + n) * 32 + 32 <= len(data):
                tile(image, data, at + n, x - left + n % (width // 8) * 8, y - top + n // (width // 8) * 8, colours)
    return image


def labels(rom):
    cells = []
    for name, index, frame in (("press start", 10, 0x376760), ("continue", 13, 0x3767BC), ("new game", 14, 0x3767D8),
                               ("resume", 15, 0x3767FC), ("trade", 12, 0x3767A0)):
        cells.append((name, sprite(rom, frame, rom.resource(TITLE, index), rom.palette(0x37B9B4, 16))))
    for row in range(25):
        at = 0x2C23B8 + 8 * row
        ids = [value for value in struct.unpack_from("4b", rom.data, at + 4) if value >= 0]
        cells.append((f"map {row}", sprite(rom, rom.word(at) & 0x1FFFFFF, b"".join(rom.resource(MAP, i) for i in ids), GREY)))
    code = rom.data
    hints = {"setup": (0x3A72A8, (0x14E8A, 0x14E8E, 0x14E92)), "use": (0x3A72C4, (0x14E9E, 0x14EA2)),
             "character": (0x3A72E8, (0x14EAE, 0x14EB2, 0x14F32)), "info by arrows": (0x3A730C, (0x14EBE, 0x14F2E, 0x14F32)),
             "to info": (0x3A7330, (0x14ECA, 0x14ECE, 0x14ED2)), "player": (0x3A734C, (0x14EDE, 0x14EE2)),
             "flip": (0x3A73BC, (0x14F1A, 0x14F1E)), "info": (0x3A73E0, (0x14F2A, 0x14F2E, 0x14F32)),
             "linking": (0x3A73FC, (0x14F4A, 0x14F4E)), "auto": (0x3A7428, (0x14F66, 0x14F6A, 0x14F6E, 0x14F72))}
    for name, (frame, immediates) in hints.items():
        cells.append((name, sprite(rom, frame, b"".join(rom.resource(MENU, code[at]) for at in immediates), GREY)))
    for index in (42, 43, 45, 59, 60, 82, 84, 51, 52, 53, 54, 55, 56, 57, 58, 67):
        data = rom.resource(MENU, index)
        image = Image.new("RGB", (32, len(data) // 16), (40, 90, 60))
        for n in range(len(data) // 32):
            tile(image, data, n, n % 4 * 8, n // 4 * 8, GREY)
        cells.append((f"menu {index}", image))
    sheet = Image.new("RGB", (1240, 1400), (0, 0, 0))
    x = y = tallest = 0
    for name, image in cells:
        image = image.resize((image.width * 3, image.height * 3), 0)
        if x + image.width > sheet.width:
            x, y, tallest = 0, y + tallest, 0
        ImageDraw.Draw(sheet).text((x, y), name, fill=(255, 255, 0))
        sheet.paste(image, (x, y + 12))
        x += max(image.width, 70) + 8
        tallest = max(tallest, image.height + 18)
    return sheet.crop((0, 0, sheet.width, y + tallest))


def screens(rom):
    atlas = b"".join(rom.resource(MENU, index) for index in range(5))
    colours = rom.palette(0x3AD8F0, 96)
    shown = (5, 9, 11, 13, 15, 16, 17, 18, 19, 21)
    sheet = Image.new("RGB", (244 * 3, 164 * 4))
    for place, index in enumerate(shown):
        for cell, entry in enumerate(struct.unpack("<640H", rom.resource(MENU, index))):
            if cell % 32 < 30 and entry & 1023 < 640:
                bank = (entry >> 12) * 16
                tile(sheet, atlas, entry & 1023, place % 3 * 244 + cell % 32 * 8, place // 3 * 164 + cell // 32 * 8,
                     colours[bank:bank + 16], True)
    return sheet.resize((sheet.width * 2, sheet.height * 2), 0)


def battle(rom):
    colours = rom.palette(0x6D83BC, 16)
    sheet = Image.new("RGB", (48, 64), (60, 60, 120))
    for row in range(4):
        parts = [struct.unpack_from("<4b", rom.data, 0x3AFF88 + 32 * row + 4 * n) for n in range(8)]
        for number, x, y, _ in reversed([part for part in parts if part[0]]):
            tile(sheet, rom.data[0x6D7CBC:0x6D83BC], number + 38, x + 4, row * 16 + 4 + y, colours)
    return sheet.resize((sheet.width * 8, sheet.height * 8), 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rom", nargs="?", type=Path, default=ROOT / "build/narikiri2_en.gba")
    parser.add_argument("--out", type=Path, default=ROOT / "work/gfx/preview")
    args = parser.parse_args()
    rom = Rom(args.rom)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, draw in (("labels", labels), ("screens", screens), ("battle", battle)):
        draw(rom).save(args.out / f"{name}.png")
    print(args.out)


if __name__ == "__main__":
    main()
