"""Let the event-text engine carry English (build transform; standard library only).

The original turns ASCII into full-width glyphs, counts bytes to break pages, wraps names in Japanese quotes, adds
honorifics and works in small buffers. tools/script.py lays pages out in advance, so here that logic is switched off.
Notes and evidence: docs/re/engine.md section 9.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from thumb import assemble  # noqa: E402

BASE = 0x08000000
BLOCK = (0x7FD000, 0x7FD400)
NEAR = (0x15C0, 0x1600)  # the body of the renderer that vwf.s replaced: within BL reach of the game's code
NEAR_STUBS = """
copy_name_near:
    ldr r3, =copy_name
    bx r3
copy_token_name_near:
    ldr r3, =copy_token_name
    bx r3
default_names_near:
    ldr r3, =default_names
    bx r3
enemy_name_near:
    ldr r3, =enemy_name
    bx r3
alloc_large:                    ; r0 * 4 bytes
    lsls r0, r0, #2
    ldr r1, =0x08003521
    bx r1
.pool
"""
# Offset, original bytes, replacement source.
PATCHES = (
    (0x16DC, "10b5031c", "ldr r3, =print_template\nbx r3\n.pool"),
    (0x98980, None, "bl alloc_large"),                      # event text with the player's names: 145 -> 580 bytes
    (0x9A4A0, "a020", "movs r0, #0xFF"),                    # one page of event text: 160 -> 255 bytes
    (0x9A4A8, "2120", "movs r0, #0x40"),                    # one name: 33 -> 64 bytes
    (0x9A4CA, "15d1", "b 0x0809A4F8"),                      # a newline is only a newline
    (0x9A7B2, None, "bl copy_token_name_near"),             # r6: the token in the text
    (0x9A7C8, "17d0", "b 0x0809A7FA"),                      # no Japanese quotes around names
    (0x9A82C, "6dd0", "b 0x0809A90A"),
    (0x9A8C6, "06a90020", """                               ; one-byte characters stay one byte
        ldr r1, [sp, #0x20]
        strb r2, [r7, r1]
        adds r1, #1
        str r1, [sp, #0x20]
        ldr r0, [sp, #0x1C]
        adds r0, #1
        str r0, [sp, #0x1C]
        ldr r0, [sp, #0x38]
        subs r0, #1
        str r0, [sp, #0x44]
        b 0x0809A90A"""),
    (0x9A99C, "f0b5", "bx lr"),                             # no page breaks by byte count
    (0x9720, "20681749", "ldr r0, [r4]\nbl default_names_near\nb 0x08009744"),
    (0x2242E, "9e2040003118", "adds r0, r6, #0\nbl enemy_name_near"),  # battle: the target's whole name
    (0x1DA64, "9e2149006144", """                           ; battle: Quickie's name, written letter by letter
        movs r1, #0x9E
        lsls r1, r1, #1
        add r1, r12
        ldr r0, =0x63697551
        str r0, [r1]
        ldr r0, =0x0065696B
        str r0, [r1, #4]
        movs r2, #0
        b 0x0801DA9A
        .pool"""),
    (0x12746, "0423", "movs r3, #5"),                      # the heading box of the strategy menu: 4 -> 5 cells
    # Name entry: only the Latin page of the grid, whose last column holds Back (row 4) and Confirm (row 5).
    (0x1A24E, "eaf7e5fe", "bl copy_name_near"),             # typed names stay one byte a letter
    (0x19EF6, "0028", "b 0x08019F08"),                      # draw the first page: now Latin (script/en/system.tsv)
    (0x19F8C, "0128", "b 0x08019FB0"),                      # type from the Latin page
    (0x19CF6, "0228", "cmp r0, #3"),                        # no page switch above Back
    (0x19D1C, "0228", "cmp r0, #3"),
    (0x19D5C, "0228", "cmp r0, #3"),
    (0x19D92, "0320", "movs r0, #4"),
)
PLAYERS = b"Julio\0\0\0Caro\0\0\0\0"
BEAT = 0x3059D0  # drawn five times, one dot at a time, before the words of whoever rescues a beaten party
HONORIFICS = {0x2BF484: "ちゃん", 0x2BF48C: "様", 0x2BF490: "さん", 0x2BF498: "親方"}


def apply(rom: bytearray, log) -> None:
    if any(log.original[BLOCK[0]:BLOCK[1]]):
        raise ValueError("the free area is not empty")
    code, labels = assemble((ROOT / "asm/events.s").read_text(encoding="utf-8"), BASE + BLOCK[0] + len(PLAYERS),
                            {"JULIO": BASE + BLOCK[0]})
    if len(PLAYERS) + len(code) > BLOCK[1] - BLOCK[0]:
        raise ValueError("events.s overflows its block")
    log.put(rom, BLOCK[0], PLAYERS + code, "events.block")
    names = {name: labels[name] | 1 for name in ("print_template", "copy_name", "copy_token_name", "default_names",
                                                   "enemy_name")}
    near, stubs = assemble(NEAR_STUBS, BASE + NEAR[0], names)
    if NEAR[0] + len(near) > NEAR[1]:
        raise ValueError("the near stubs overflow")
    log.put(rom, NEAR[0], near, "events.near")
    for offset, original, text in PATCHES:
        known = {**names, **{name: at for name, at in stubs.items() if name.endswith(("_near", "_large"))}}
        patch, _ = assemble(text, BASE + offset, known)
        if original:
            start = bytes.fromhex(original)
            if bytes(log.original[offset:offset + len(start)]) != start:
                raise ValueError(f"unexpected code at 0x{offset:X}")
        log.put(rom, offset, patch, f"events.{offset:06x}")
    for offset, text in HONORIFICS.items():
        log.put(rom, offset, b"\0", "events.honorific", assert_orig=text.encode("cp932")[:1])
    log.put(rom, BEAT, b". \0", "events.beat", assert_orig="・".encode("cp932") + b"\0")
