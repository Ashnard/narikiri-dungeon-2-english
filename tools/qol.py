"""Optional conveniences (build transform; standard library only). Never part of the normal patch.

- Dungeons: running is the default and holding B walks. The original walks, and runs while B is held.
  Surprise attacks, which only happen while running, are much rarer.
- Text: holding R shows pages at once and turns them.
- Clothing trades: with no other console, an outfit can be traded for its counterpart.

Notes and evidence: docs/re/engine.md section 11.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from thumb import assemble  # noqa: E402

BASE = 0x08000000
BLOCK = (0x7FE000, 0x7FE400)  # end padding, see docs/re/engine.md section 8
NEAR = (0x1610, 0x16D8)       # the rest of the renderer body freed by asm/vwf.s: within BL reach of the game's code
OUTFITS = 201
RECORD, SOLO = 0xEC, 0xE8     # the trade screen's record grows from 0xE8 bytes; SOLO is the first new one
TEXTS = {
    "OFFER": "%lTrade clothing: press the A Button. You can trade without a Game Link Cable, too.",
    "NO_PARTNER": "%lNo partner was found.\nTrade without a cable?",
}
CHOICES, CHOICES_LITERAL = 0x373760, 0xA4918

NEAR_CODE = """
.equ HELD, 0x03003370
.equ PRESSED, 0x03003368
.equ WINDOW, 0x03000040
; Before the pause after a letter. r5: its length in frames. Out: r0 length, flags from cmp r0, #0.
letter_pause:
    ldr r0, =WINDOW
    ldrb r0, [r0, #11]
    cmp r0, #0
    bne keep_pause              ; text that no button may hurry
    ldr r0, =HELD
    ldrh r0, [r0]
    lsrs r0, r0, #9             ; R is bit 8
    bcc keep_pause
    movs r0, #0
    str r0, [r5]
keep_pause:
    ldr r0, [r5]
    cmp r0, #0
    bx lr
; Once a frame at the end of a page. r7: frames waited. Out: r1 buttons just pressed.
page_wait:
    ldr r0, =PRESSED
    ldrh r1, [r0]
    cmp r7, #PAGE_FRAMES
    blt no_turn
    ldr r0, =HELD
    ldrh r0, [r0]
    lsrs r0, r0, #9
    bcc no_turn
    movs r1, #1
no_turn:
    bx lr
start_near:
    ldr r3, =start
    bx r3
connect_near:
    ldr r3, =connect
    bx r3
transfer_near:
    ldr r3, =transfer
    bx r3
state_near:
    ldr r3, =state
    bx r3
.pool
"""
PAGE_FRAMES = 8  # how long a finished page stays while R is held
AMBUSH = 6       # chances in 128 for each of the two surprise attacks while running; the original has 38
FAR = 13         # as in the original

# Offset, original bytes, replacement source.
PATCHES = (
    (0x7DAC4, "00d0", "bne 0x0807DAC8"),            # speed: B held keeps the walking speed
    (0x7F8B2, "16d0", "bne 0x0807F8E2"),            # how a battle starts: the running odds go with running, not with B
    # A random number from 0 to 127 picks the start of a battle met while running. Up to the first limit the enemies come
    # from behind, up to the second from both sides, up to the third they stand far away, above it all is normal.
    (0x7F8C2, "252c", f"cmp r4, #{AMBUSH - 1}"),
    (0x7F8D4, "4b2c", f"cmp r4, #{2 * AMBUSH - 1}"),
    (0x7F8DC, "582c", f"cmp r4, #{2 * AMBUSH + FAR - 1}"),
    (0x156C, "28680028", "bl letter_pause"),
    (0x242C, "0c480188", "bl page_wait"),
    (0xA44B0, "e821", f"movs r1, #{RECORD}"),
    (0xA44BA, "e821", f"movs r1, #{RECORD}"),
    (0xA3F7A, "00f0a1fc", "bl start_near"),
    (0xA49A2, "00f017f8", "bl connect_near"),
    (0xA4A72, "fff78bfb", "bl transfer_near"),
    (0xA456C, "00f06af9", "bl state_near"),
)

# Counterparts of the outfits that do not come as a male and female pair (31-32, 33-34, ...): characters by their
# company, the others by element.
SPECIAL_PAIRS = (
    (1, 3), (2, 5), (4, 26), (6, 23),               # Cress Mint, Chester Arche, Claus Mirald, Suzu Dhaos
    (7, 8), (9, 10), (11, 12), (13, 14),            # Stahn Rutee, Leon Philia, Woodrow Chelsea, Mary Kongman
    (15, 27), (16, 17), (18, 19), (20, 21),         # Johnny Ami, Reid Farah, Keele Meredy, Max Chat
    (22, 25), (24, 28),                             # Ras Celsius, Lilith Dymlos
    (45, 60), (46, 59), (61, 62),                   # Gambler Model, Dancer Magician, Valkyrie Driller
    (163, 187), (167, 188), (168, 189), (169, 190),  # dancers and magicians of fire, thunder, light and dark
    (164, 165), (166, 170),
)


def counterparts() -> bytes:
    table = [0] * OUTFITS
    for one, other in SPECIAL_PAIRS:
        table[one], table[other] = other, one
    number = 1
    while number < OUTFITS:
        if table[number]:
            number += 1
            continue
        table[number], table[number + 1] = number + 1, number
        number += 2
    return bytes(table)


def apply(rom: bytearray, log) -> None:
    """Runs last: it reads a pointer that tools/script.py may have moved."""
    if any(log.original[BLOCK[0]:BLOCK[1]]):
        raise ValueError("the free area is not empty")
    data, constants = counterparts(), {"COUNTERPART": BASE + BLOCK[0], "SOLO": SOLO}
    for name, text in TEXTS.items():
        constants[name] = BASE + BLOCK[0] + len(data)
        data += text.encode("ascii") + b"\0"
    data += bytes(-len(data) % 4)
    # The trade screen copies its two first messages from a table: ours has the new offer and the script's farewell.
    choices = BASE + BLOCK[0] + len(data)
    data += constants["OFFER"].to_bytes(4, "little") + rom[CHOICES + 4:CHOICES + 8]
    log.put(rom, CHOICES_LITERAL, choices.to_bytes(4, "little"), "qol.choices",
            assert_orig=(BASE + CHOICES).to_bytes(4, "little"))
    code, labels = assemble((ROOT / "asm/qol.s").read_text(encoding="utf-8"), BASE + BLOCK[0] + len(data), constants)
    if len(data) + len(code) > BLOCK[1] - BLOCK[0]:
        raise ValueError("qol.s overflows its block")
    log.put(rom, BLOCK[0], data + code, "qol.block")
    targets = {name: labels[name] | 1 for name in ("start", "connect", "transfer", "state")}
    near, stubs = assemble(NEAR_CODE, BASE + NEAR[0], {**targets, "PAGE_FRAMES": PAGE_FRAMES})
    if NEAR[0] + len(near) > NEAR[1]:
        raise ValueError("the near code overflows")
    log.put(rom, NEAR[0], near, "qol.near")
    for offset, original, text in PATCHES:
        patch, _ = assemble(text, BASE + offset, stubs)
        log.put(rom, offset, patch, f"qol.{offset:06x}", assert_orig=bytes.fromhex(original))
