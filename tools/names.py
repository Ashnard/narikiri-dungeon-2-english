"""Variable-width names and lists in the 8x8 tile layer (build transform; standard library only).

asm/names.s composes narrow letters into tiles; this places it with its glyphs and hooks the loop of the game's compact
renderer. `measure()` gives the width the game will draw. Evidence: docs/re/engine.md section 10.
"""
from __future__ import annotations

import functools
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import textgfx  # noqa: E402
from gba_compress import decompress  # noqa: E402
from thumb import assemble  # noqa: E402

BASE = 0x08000000
SHEET = ROOT / "graphics/fonts/narrow.txt"
BLOCK = (0x7FD400, 0x7FE000)
NEAR = (0x1600, 0x1610)  # freed renderer body, after the stubs of tools/events.py
HOOK, HOOK_ORIGINAL = 0x1ADE, bytes.fromhex("14780a2c")  # ldrb r4, [r2]; cmp r4, #10
CHARACTERS = [chr(code) for code in range(0x20, 0x7F)]
SPACE, FIRST_KANA = 3, 0x71


@functools.cache
def glyphs() -> dict[str, tuple[int, bytes]]:
    """Advance and 8 row masks (bit 0 leftmost) for every printable ASCII character."""
    out = {" ": (SPACE, bytes(8))}
    for number, line in enumerate(SHEET.read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("# ") and " " in line[2:]:
            continue
        ch, picture = line.split(" ", 1)
        rows = picture.split("/")
        size = len(rows[0])
        if ch in out or len(ch) != 1 or len(rows) > 8 or size > 7 or any(len(row) != size or set(row) - set("#.") for row in rows):
            raise ValueError(f"narrow.txt:{number}: bad glyph")
        masks = bytes(sum(1 << x for x, mark in enumerate(row) if mark == "#") for row in rows)
        out[ch] = (size + 1, masks + bytes(8 - len(masks)))
    missing = [ch for ch in CHARACTERS if ch not in out]
    if missing or len(out) != len(CHARACTERS):
        raise ValueError(f"narrow.txt lacks {''.join(missing)}")
    return out


def cells(text: str) -> int:
    """8-pixel cells that asm/names.s uses for one line of ASCII text."""
    total, at = 0, 0
    while at < len(text):
        run = re.match(r"[!-~]+(?: (?=[!-~]*[A-Za-z])[!-~]+)*", text[at:])
        if not run or not re.search("[a-z]", run[0]):
            total, at = total + 1, at + 1
            continue
        pixels = sum(glyphs()[ch][0] for ch in run[0]) - 1
        size = -(-pixels // 8)
        at += len(run[0])
        total += max(size, len(run[0])) if text[at:at + 2] == "  " else size
    return total


def kana(original: bytes) -> bytes:
    start, end = textgfx.SMALL_FONT
    font = decompress(original[start:end])
    out = bytearray()
    for tile in range(FIRST_KANA, FIRST_KANA + 128):
        for row in range(8):
            line = font[tile * 32 + row * 4:tile * 32 + row * 4 + 4]
            out.append(sum(1 << x for x in range(8) if line[x // 2] >> 4 * (x % 2) & 15 == 15))
    return bytes(out)


def build_block(original: bytes) -> tuple[bytes, int]:
    start = BASE + BLOCK[0]
    letters = b"".join(glyphs()[ch][1] for ch in CHARACTERS)
    advances = bytes(glyphs()[ch][0] for ch in CHARACTERS) + b"\0"
    kana_data = kana(original)
    data = letters + advances + kana_data
    code, labels = assemble((ROOT / "asm/names.s").read_text(encoding="utf-8"), start + len(data), {
        "NARROW": start, "NARROW_WIDTHS": start + len(letters), "KANA": start + len(letters) + len(advances)})
    if len(data) + len(code) > BLOCK[1] - BLOCK[0]:
        raise ValueError("names.s overflows its block")
    return data + code, labels["draw_names"]


def apply(rom: bytearray, log) -> None:
    if any(log.original[BLOCK[0]:BLOCK[1]]):
        raise ValueError("the free area is not empty")
    block, entry = build_block(log.original)
    log.put(rom, BLOCK[0], block, "names.block")
    near, _ = assemble("ldr r3, =draw_names\nbx r3\n.pool", BASE + NEAR[0], {"draw_names": entry | 1})
    if len(near) > NEAR[1] - NEAR[0]:
        raise ValueError("the near stub overflows")
    log.put(rom, NEAR[0], near, "names.near")
    hook, _ = assemble("bl target", BASE + HOOK, {"target": BASE + NEAR[0]})
    log.put(rom, HOOK, hook, "names.hook", assert_orig=HOOK_ORIGINAL)
