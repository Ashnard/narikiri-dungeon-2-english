"""Bake TrueType pixel fonts into the text glyph sheets the build reads (needs Pillow; the build does not).

    python -X utf8 tools/bake_fonts.py

Each source is rendered at its native pixel size without smoothing, so every glyph is exact. Rows are aligned on one
baseline: the sheet's `top` is the cap line. Re-run only when a source font or size changes; hand-drawn sheets
(hint.txt, tiny.txt) are not touched.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.,!?'-:/&+()"
# sheet name -> (font file, native pixel size)
SOURCES = {"menu": ("RetroSans.ttf", 17, CHARS), "label": ("PixelSans.ttf", 11, CHARS),
           "text": ("PixelSans.ttf", 11, "".join(map(chr, range(0x21, 0x7F))))}
# Glyphs drawn here, most because the source squeezes them into five columns; rows end on the baseline.
DRAWN = {"text": {
    "M": ("#.....#", "##...##", "#.#.#.#", "#..#..#", "#.....#", "#.....#", "#.....#"),
    "W": ("#.....#", "#.....#", "#.....#", "#..#..#", "#.#.#.#", "##...##", "#.....#"),
    "m": ("######.", "#..#..#", "#..#..#", "#..#..#", "#..#..#"),
    "w": ("#..#..#", "#..#..#", "#..#..#", "#..#..#", ".##.##."),
    "~": (".##..#", "#..##.", "......", "......"),  # mid-height: the source's reads as "^"
    "%": ("##...#", "##..#.", "...#..", "...#..", "..#...", ".#..##", "#...##")}}


def bake(name: str, filename: str, size: int, chars: str) -> str:
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.truetype(str(ROOT / "fonts" / filename), size)
    pad = size

    def ink(ch):
        image = Image.new("1", (size * 3, size * 4), 0)
        draw = ImageDraw.Draw(image)
        draw.fontmode = "1"
        draw.text((pad, pad), ch, font=font, fill=1)
        return {(x, y) for y in range(image.height) for x in range(image.width) if image.getpixel((x, y))}

    glyphs = {ch: ink(ch) for ch in chars}
    top = min(y for _, y in glyphs["H"])
    base = max(y for _, y in glyphs["H"])
    for ch, rows in DRAWN.get(name, {}).items():
        glyphs[ch] = {(x, base - len(rows) + 1 + y) for y, row in enumerate(rows)
                      for x, mark in enumerate(row) if mark == "#"}
    lowest = max(y for points in glyphs.values() for _, y in points)
    highest = min(y for points in glyphs.values() for _, y in points)
    lines = [f"# {name}: baked from fonts/{filename} at {size} px by tools/bake_fonts.py",
             f"@metrics above={top - highest} cap={base - top + 1} below={lowest - base}", "@space 3"]
    for ch, points in glyphs.items():
        left, right = min(x for x, _ in points), max(x for x, _ in points)
        lines.append(f"= {ch}")
        for y in range(highest, lowest + 1):
            lines.append("".join("#" if (x, y) in points else "." for x in range(left, right + 1)))
    return "\n".join(lines) + "\n"


def main():
    for name, (filename, size, chars) in SOURCES.items():
        path = ROOT / "graphics/fonts" / f"{name}.txt"
        path.write_text(bake(name, filename, size, chars), encoding="utf-8", newline="\n")
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
