"""Draw the English title logo into graphics/title.txt (needs Pillow; the build only reads the text file).

    python -X utf8 tools/draw_title.py [--preview OUT.png]

The emblem, the big 2 with its (R) and the ribbon's ends are the original pixels, read from rom/narikiri2.gba at build
time by tools/textgfx.py; this file holds only what is new. The letter shapes are our own, drawn here from polygons
and ellipses. Colour numbers are those of the game's title palettes; '.' leaves the original pixel, '0' clears it.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import textgfx  # noqa: E402

SCALE = 16
WIDTH, HEIGHT = 192, 112  # canvas of the logo; its corner is at screen (24, -4)

# --- large capitals: 100 units high, y down ---------------------------------------------------------------------------
STEM, THIN, FOOT = 25, 12, 9


class Glyph:
    """Shapes in letter units, painted at SCALE pixels a screen pixel."""

    def __init__(self, width: float, cap: float):
        self.unit = cap * SCALE / 100
        self.width = width
        self.image = Image.new("L", (round(width * self.unit) + 1, round(100 * self.unit) + 1))
        self.pen = ImageDraw.Draw(self.image)

    def poly(self, *points, fill=255):
        self.pen.polygon([(x * self.unit, y * self.unit) for x, y in points], fill=fill)

    def oval(self, x0, y0, x1, y1, fill=255):
        self.pen.ellipse([v * self.unit for v in (x0, y0, x1, y1)], fill=fill)

    def box(self, x0, y0, x1, y1, fill=255):
        self.poly((x0, y0), (x1, y0), (x1, y1), (x0, y1), fill=fill)

    def foot(self, x0, x1, reach, top: bool):
        """Bracketed serif on the stem x0..x1 at the head or the foot of the letter."""
        y, d = (0, 1) if top else (100, -1)
        self.poly((x0 - reach, y), (x1 + reach, y), (x1 + reach, y + d * FOOT * 0.5), (x1 + 2, y + d * FOOT * 1.2),
                  (x1, y + d * FOOT * 2.6), (x0, y + d * FOOT * 2.6), (x0 - 2, y + d * FOOT * 1.2),
                  (x0 - reach, y + d * FOOT * 0.5))

    def stem(self, x0, x1, reach=9, top=True, bottom=True):
        self.box(x0, 0, x1, 100)
        if top:
            self.foot(x0, x1, reach, True)
        if bottom:
            self.foot(x0, x1, reach, False)


def letter(ch: str, cap: float) -> Glyph:
    if ch == "I":
        g = Glyph(47, cap)
        g.stem(10, 10 + STEM)
    elif ch == "N":
        g = Glyph(108, cap)
        g.stem(12, 12 + THIN + 3, 11, top=False)
        g.stem(80, 80 + THIN + 3, 11, bottom=False)
        g.poly((0, 0), (34, 0), (96, 78), (96, 100), (82, 100), (12, 14), (0, 9))
    elif ch == "A":
        g = Glyph(108, cap)
        g.poly((42, 0), (62, 0), (102, 100), (70, 100), (45, 30), (24, 100), (10, 100))
        g.box(24, 60, 74, 73)
        g.foot(12, 22, 11, False)
        g.foot(72, 98, 9, False)
    elif ch == "R":
        g = Glyph(100, cap)
        g.oval(34, 0, 90, 56)
        g.box(30, 0, 62, 56)
        g.oval(44, 12, 65, 44, fill=0)
        g.box(30, 12, 54, 44, fill=0)
        g.poly((44, 48), (70, 48), (100, 100), (69, 100))
        g.stem(9, 9 + STEM)
    elif ch == "K":
        g = Glyph(104, cap)
        g.poly((76, 0), (94, 0), (48, 56), (34, 56))
        g.poly((44, 44), (66, 30), (103, 100), (71, 100))
        g.foot(74, 88, 9, True)
        g.stem(9, 9 + STEM)
    elif ch == "D":
        g = Glyph(104, cap)
        g.oval(10, 0, 103, 100)
        g.box(0, 0, 40, 100, fill=0)
        g.box(30, 0, 58, 100)
        g.oval(26, 13, 75, 87, fill=0)
        g.stem(9, 9 + STEM)
    elif ch == "U":
        g = Glyph(104, cap)
        g.oval(10, 34, 95, 101)
        g.box(0, 0, 104, 66, fill=0)
        g.oval(37, 40, 81, 88, fill=0)
        g.box(10, 0, 37, 67)
        g.box(81, 0, 95, 67)
        g.foot(10, 37, 9, True)
        g.foot(81, 95, 9, True)
    elif ch == "G":
        g = Glyph(106, cap)
        g.oval(0, -1, 100, 101)
        g.oval(29, 12, 84, 88, fill=0)
        g.box(60, 30, 106, 55, fill=0)
        g.poly((76, 6), (93, 0), (93, 36), (84, 36), (72, 18))
        g.box(69, 56, 95, 90)
        g.box(58, 52, 104, 62)
    elif ch == "E":
        g = Glyph(90, cap)
        g.box(9, 0, 80, 12)
        g.box(9, 88, 84, 100)
        g.box(30, 43, 62, 55)
        g.poly((66, 0), (81, 0), (82, 32), (74, 32))
        g.poly((86, 66), (78, 66), (66, 100), (84, 100))
        g.box(57, 34, 65, 64)
        g.stem(9, 9 + STEM)
    elif ch == "O":
        g = Glyph(106, cap)
        g.oval(0, -1, 106, 101)
        g.oval(29, 12, 77, 88, fill=0)
    else:
        raise ValueError(ch)
    return g


def word_mask(lines) -> Image.Image:
    """Coverage of the letters at SCALE times the canvas size. lines: (text, left, right, top, cap height)."""
    mask = Image.new("L", (WIDTH * SCALE, HEIGHT * SCALE))
    for text, left, right, top, cap in lines:
        glyphs = [letter(ch, cap) for ch in text]
        gap = (right - left - sum(g.width for g in glyphs) * cap / 100) / (len(glyphs) - 1)
        x = left
        for g in glyphs:
            at = (round(x) * SCALE, top * SCALE)  # whole pixels keep equal letters equal
            box = (*at, at[0] + g.image.width, at[1] + g.image.height)
            mask.paste(ImageChops.lighter(mask.crop(box), g.image), at)
            x += g.width * cap / 100 + gap
    return mask


def grow(mask: Image.Image, radius: float) -> Image.Image:
    """Dilate by a disc, working at SCALE."""
    small = mask.resize((mask.width // 4, mask.height // 4), Image.BOX).point(lambda v: 255 if v > 127 else 0)
    r = radius * SCALE / 4
    out, reach = small.copy(), int(r)
    spans = {}
    for dy in range(-reach, reach + 1):
        spans.setdefault(int((r * r - dy * dy) ** 0.5), []).append(dy)
    for span, rows in spans.items():
        wide, done = small, 0
        while done < span:  # doubling makes the horizontal smear cheap
            step = min(max(1, done), span - done)
            wide = ImageChops.lighter(ImageChops.offset(wide, step, 0), ImageChops.offset(wide, -step, 0))
            wide = ImageChops.lighter(wide, small)
            done += step
        for dy in rows:
            out = ImageChops.lighter(out, ImageChops.offset(wide, 0, dy))
    return out.resize(mask.size, Image.NEAREST)


def coverage(mask: Image.Image) -> list[list[float]]:
    small = mask.resize((WIDTH, HEIGHT), Image.BOX)
    data = small.tobytes()
    return [[data[y * WIDTH + x] / 255 for x in range(WIDTH)] for y in range(HEIGHT)]


LINES = (("NARIKIRI", 5, 161, 47, 18), ("DUNGEON", 5, 157, 71, 18))
FACE = (10, 10, 11, 11, 12, 12, 13, 13, 15)  # cream to gold, top to bottom
BEVEL, DROP = 2.0, 3


def big_letters():
    mask = word_mask(LINES)
    face = coverage(mask)
    rim_mask = grow(mask, BEVEL)
    drop_mask = rim_mask
    for dy in range(1, DROP + 1):
        drop_mask = ImageChops.lighter(drop_mask, ImageChops.offset(rim_mask, 0, dy * SCALE))
    rim, drop = coverage(rim_mask), coverage(drop_mask)
    halo = coverage(grow(drop_mask, 1.8))
    image = [[0] * WIDTH for _ in range(HEIGHT)]
    glow = [[0] * WIDTH for _ in range(HEIGHT)]
    for y in range(HEIGHT):
        line = next((item for item in LINES if item[3] - 1 <= y <= item[3] + item[4]), None)
        for x in range(WIDTH):
            if face[y][x] >= 0.55:
                step = (y - line[3]) * len(FACE) // line[4]
                image[y][x] = FACE[max(0, min(len(FACE) - 1, step))]
            elif face[y][x] >= 0.3:
                image[y][x] = 4 if y - line[3] < line[4] // 2 else 14
            elif rim[y][x] >= 0.5:
                lit = rim[y - 1][x] < 0.5 or rim[y][x - 1] < 0.5
                image[y][x] = 5 if lit else 6
            elif drop[y][x] >= 0.5:
                image[y][x] = 9 if rim[y - 1][x] < 0.5 else 8
            elif drop[y][x] >= 0.2:
                image[y][x] = 3
            if halo[y][x] >= 0.5:
                glow[y][x] = 6
    open_ = {(x, y) for y in range(HEIGHT) for x in range(WIDTH) if not glow[y][x]}
    while open_:  # close pinholes in the glow
        hole = textgfx.component(open_, next(iter(open_)))
        open_ -= hole
        if len(hole) <= 12:
            for x, y in hole:
                glow[y][x] = 6
    return image, glow


# --- ribbon lettering: 9 pixels high, hand drawn ------------------------------------------------------------------------
SMALL = {
    "T": ("#######", "#.##..#", "..##...", "..##...", "..##...", "..##...", "..##...", "..##...", ".####.."),
    "A": ("...#...", "..##...", "..###..", ".#.##..", ".#.##..", ".#####.", "#...##.", "#...##.", "##.####"),
    "L": ("####..", ".##...", ".##...", ".##...", ".##...", ".##...", ".##..#", ".##..#", "######"),
    "E": ("######", ".##..#", ".##...", ".##.#.", ".####.", ".##.#.", ".##...", ".##..#", "######"),
    "S": (".###.#", "##..##", "##...#", "####..", ".####.", "..####", "#...##", "##..##", "#.###."),
    "O": ("..###..", ".##.##.", "##...##", "##...##", "##...##", "##...##", "##...##", ".##.##.", "..###.."),
    "F": ("######", ".##..#", ".##...", ".##.#.", ".####.", ".##.#.", ".##...", ".##...", "####.."),
    "H": ("####.###", ".##...#.", ".##...#.", ".##...#.", ".######.", ".##...#.", ".##...#.", ".##...#.", "####.###"),
    "W": ("###.##.##", ".##.##..#", ".##.##..#", ".##.###.#", "..##.##.#", "..##.###.", "..##.###.", "...#..#..",
          "...#..#.."),
    "R": ("#####..", ".##.##.", ".##.##.", ".##.##.", ".####..", ".##.#..", ".##.##.", ".##.##.", "###..##"),
    "D": ("#####..", ".##.##.", ".##..##", ".##..##", ".##..##", ".##..##", ".##..##", ".##.##.", "#####.."),
}
RIBBON_TEXT, RIBBON_LEFT, RIBBON_RIGHT = "TALES OF THE WORLD", 28, 151


def ribbon_curve(x: float) -> float:
    """Height of the ribbon's top edge at x: an arc, as in the original."""
    return 22.3 + ((x - 89.5) / 62) ** 2 * 5.2


def ribbon():
    """The band between the two folded ends (which stay as they are) with the lettering on it."""
    image = [["."] * WIDTH for _ in range(HEIGHT)]
    for x in range(26, 155):
        top, bottom = ribbon_curve(x), ribbon_curve(x) + 15.6
        for y in range(16, 48):
            if y < round(top) - 3 or y > round(bottom) + 2:
                continue
            if not round(top) <= y <= round(bottom):
                image[y][x] = "0"
            elif y == round(top):
                image[y][x] = "c"
            elif y == round(top) + 1:
                image[y][x] = "e"
            elif y >= round(bottom) - 1:
                image[y][x] = "5" if y < round(bottom) else "6"
            else:
                image[y][x] = "f"
    gap, space = 1, 3
    size = sum(space if ch == " " else len(SMALL[ch][0]) + gap for ch in RIBBON_TEXT) - gap
    x = round((RIBBON_LEFT + RIBBON_RIGHT + 1 - size) / 2)
    ink = {}
    for ch in RIBBON_TEXT:
        if ch == " ":
            x += space
            continue
        rows = SMALL[ch]
        top = round(ribbon_curve(x + len(rows[0]) / 2) + 3.4)
        for dy, row in enumerate(rows):
            for dx, cell in enumerate(row):
                if cell == "#":
                    ink[x + dx, top + dy] = "7" if dy < 5 else "8" if dy < 8 else "9"
        x += len(rows[0]) + gap
    for px, py in ink:  # dark foot and right side
        for dx, dy in ((1, 1), (0, 1), (1, 0)):
            if (px + dx, py + dy) not in ink:
                image[py + dy][px + dx] = "6"
    for (px, py), colour in ink.items():
        image[py][px] = colour
    return image


# --- copyright line: 7 pixels high, as the line below it --------------------------------------------------------------------
TINY = {
    "M": ("#...#", "##.##", "#####", "#.#.#", "#...#", "#...#", "#...#"), "U": ("#..#",) * 6 + (".##.",),
    "T": ("###", ".#.", ".#.", ".#.", ".#.", ".#.", ".#."), "S": (".###", "#...", "#...", ".##.", "...#", "...#", "###."),
    "I": ("#",) * 7, "N": ("#..#", "##.#", "##.#", "#.##", "#.##", "#..#", "#..#"),
    "O": (".##.", "#..#", "#..#", "#..#", "#..#", "#..#", ".##."), "A": (".##.", "#..#", "#..#", "####", "#..#", "#..#", "#..#"),
    "K": ("#..#", "#..#", "#.#.", "##..", "#.#.", "#..#", "#..#"), "E": ("###", "#..", "#..", "##.", "#..", "#..", "###"),
    "F": ("###", "#..", "#..", "##.", "#..", "#..", "#.."), "J": ("..#", "..#", "..#", "..#", "..#", "#.#", ".#."),
    "H": ("#..#", "#..#", "#..#", "####", "#..#", "#..#", "#..#"),
    "©": (".#####.", "#.....#", "#.###.#", "#.#...#", "#.###.#", "#.....#", ".#####."),
}
ARTISTS = "©MUTSUMI INOMATA  ©KOSUKE FUJISHIMA"


def artists():
    """Replaces the upper line of the copyright picture (224x32, corner at screen (8, 128)); rows 0-20."""
    image = [["0"] * 224 for _ in range(21)]
    advance = lambda ch: 4 if ch == " " else len(TINY[ch][0]) + (2 if ch == "©" else 1)
    size = sum(map(advance, ARTISTS)) - 1
    x, ink = min((224 - size) // 2, 191 - size), set()
    for ch in ARTISTS:
        if ch != " ":
            ink |= {(x + dx, 12 + dy) for dy, row in enumerate(TINY[ch]) for dx, cell in enumerate(row) if cell == "#"}
        x += advance(ch)
    for px, py in ink:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                image[py + dy][px + dx] = "9"
    for px, py in ink:
        image[py][px] = "1"
    return image


def main():
    letters, glow = big_letters()
    digits = "0123456789abcdef"
    pictures = {
        "letters": [[digits[v] for v in row] for row in letters],
        "halo": [["6" if v else "." for v in row] for row in glow],
        "ribbon": ribbon(),
        "artists": artists(),
    }
    out = ["# Title logo, drawn by tools/draw_title.py. Hexadecimal colour numbers; '.' is the original pixel or nothing."]
    for name, rows in pictures.items():
        out += [f"= {name}", *("".join(row) for row in rows)]
    (ROOT / "graphics/title.txt").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    if "--preview" in sys.argv:
        preview(Path(sys.argv[sys.argv.index("--preview") + 1]))


def preview(path: Path) -> None:
    """The title screen's sprites on a leaf-green ground, at four times their size, in the unfaded palettes."""
    source = (ROOT / "rom/narikiri2.gba").read_bytes()
    archive = textgfx.Archive(source, textgfx.TITLE)
    palettes = archive.read(0)
    screen = Image.new("RGB", (240, 160), (120, 170, 70))
    layers = textgfx.logo_layers(archive.read(9))
    parts = ((layers["emblem"], 1, 24, -4), (layers["letters"], 2, 24, -4), (layers["ribbon"], 0, 24, -4),
             (textgfx.copyright_picture(archive.read(16)), 3, 8, 128))
    for image, bank, left, top in parts:
        for y, row in enumerate(image):
            for x, value in enumerate(row):
                if value and 0 <= left + x < 240 and 0 <= top + y < 160:
                    raw = int.from_bytes(palettes[bank * 32 + value * 2:bank * 32 + value * 2 + 2], "little")
                    screen.putpixel((left + x, top + y), tuple((raw >> s & 31) * 255 // 31 for s in (0, 5, 10)))
    screen.resize((960, 640), Image.NEAREST).save(path)


if __name__ == "__main__":
    main()
