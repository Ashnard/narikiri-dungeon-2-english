"""Variable-width dialogue text (build transform; standard library only).

asm/vwf.s replaces the full-size text renderer; this places it, its glyphs and the two entry stubs, and measures text
the same way the game will. Evidence for the ROM and RAM it uses: docs/re/engine.md section 8.

    python -X utf8 tools/vwf.py "Some English line"     # pixel width and wrapped lines
"""
from __future__ import annotations

import functools
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from textgfx import Font, GraphicsError  # noqa: E402
from thumb import assemble  # noqa: E402

SOURCE = ROOT / "asm/vwf.s"
FREE = (0x7FC000, 0x800000)  # end padding of the ROM, proven unused by a trap-fill tour
DRAW_TEXT, SET_CURSOR = 0x15B8, 0x1710
# First bytes of the routines being replaced: the build must be patching the code the notes describe.
DRAW_TEXT_ORIGINAL = bytes.fromhex("70b582b0041c0026")
SET_CURSOR_ORIGINAL = bytes.fromhex("034b1a7812181a71")
ASCII_CODES = 0x0CADA4
LATIN_STOPS = {",": (b"\x81\x41", b"\x81\x43"), ".": (b"\x81\x42", b"\x81\x44")}  # were the Japanese comma and stop
SPACE, CAP_ROW, LINE = 4, 4, 216  # word gap; row of the cap line in the 16-row cell; pixels in a dialogue line
CHARACTERS = [chr(code) for code in range(0x20, 0x7F)]


def glyphs() -> tuple[list[int], list[list[int]]]:
    """Advance and 16 row masks (bit 0 leftmost) for every printable ASCII character; digits share one width."""
    font = Font("text")
    missing = [ch for ch in CHARACTERS[1:] if ch not in font.glyphs]
    if missing:
        raise GraphicsError(f"text.txt lacks {''.join(missing)}")
    digit = max(len(font.glyphs[ch][0]) for ch in "0123456789") + 1
    advances, rows = [SPACE], [[0] * 16]
    for ch in CHARACTERS[1:]:
        picture = font.glyphs[ch]
        width = len(picture[0])
        advance = digit if ch.isdigit() else width + 1
        left = (advance - 1 - width) // 2
        cell = [0] * 16
        for y, line in enumerate(picture):
            cell[CAP_ROW - font.above + y] = sum(1 << left + x for x, mark in enumerate(line) if mark == "#")
        advances.append(advance)
        rows.append(cell)
    return advances, rows


@functools.cache
def widths() -> dict[str, int]:
    return dict(zip(CHARACTERS, glyphs()[0]))


def advance_table() -> int:
    """Address of the letters' widths in the built ROM, a byte each from the space on."""
    return 0x08000000 + FREE[0] + 32 * len(glyphs()[1])


def build_block() -> tuple[bytes, dict[str, int]]:
    advances, rows = glyphs()
    start = 0x08000000 + FREE[0]
    glyph_data = b"".join(struct.pack("<16H", *cell) for cell in rows)
    advance_data = bytes(advances) + b"\0"
    constants = {"GLYPHS": start, "ADVANCE": advance_table(), "SPACE": SPACE,
                 "DIGIT": advances[ord("0") - 0x20]}
    code_at = start + len(glyph_data) + len(advance_data)
    code, labels = assemble(SOURCE.read_text(encoding="utf-8"), code_at, constants)
    block = glyph_data + advance_data + code
    if FREE[0] + len(block) > FREE[1]:
        raise GraphicsError("variable-width block overflows the free area")
    return block, labels


def apply(rom: bytearray, log) -> None:
    if any(log.original[FREE[0]:FREE[1]]):
        raise GraphicsError("the free area is not empty")
    block, labels = build_block()
    log.put(rom, FREE[0], block, "vwf.block")
    for offset, original, label in ((DRAW_TEXT, DRAW_TEXT_ORIGINAL, "draw_text"),
                                    (SET_CURSOR, SET_CURSOR_ORIGINAL, "set_cursor")):
        stub, _ = assemble(f"ldr r3, ={labels[label] | 1}\nbx r3\n.pool", 0x08000000 + offset)
        log.put(rom, offset, stub, f"vwf.{label}", assert_orig=original)
    for ch, (old, new) in LATIN_STOPS.items():  # for the few routines that still turn ASCII into full-width glyphs
        log.put(rom, ASCII_CODES + 2 * (ord(ch) - 0x20), new, f"vwf.stop.{ord(ch):02X}", assert_orig=old)


def wrap(text: str, line: int = LINE) -> list[tuple[str, int]]:
    """Lines and pen positions of printable ASCII text and newlines, following draw_text in asm/vwf.s step by step."""
    advances, _ = glyphs()
    advance = lambda ch: advances[ord(ch) - 0x20]
    lines, current, pen, before = [], "", 0, ""
    for at, ch in enumerate(text):
        if ch == "\n":
            lines.append((current, pen))
            current, pen, before = "", 0, ""
            continue
        if ch == " ":
            rest = text[at:].lstrip(" ")
            run = len(text) - at - len(rest)
            padding = rest[:1] in tuple("0123456789") and (run > 1 or before in ("", " ", ":"))
            step = advance("0") if padding else SPACE
            pen = min(pen + step, line)
        else:
            if before in ("", " "):
                word = re.match(r"[!-~]+", text[at:])[0]
                size = sum(map(advance, word)) - 1
                fits = pen + size <= line or size > line
            else:
                fits = True
            if not fits or pen + advance(ch) - 1 > line:
                lines.append((current, pen))
                current, pen = "", 0
            pen = min(pen + advance(ch), line)
        current, before = current + ch, ch
    return [*lines, (current, pen)]


if __name__ == "__main__":
    for content, pixels in wrap(" ".join(sys.argv[1:])):
        print(f"{pixels:4d}  {content}")
