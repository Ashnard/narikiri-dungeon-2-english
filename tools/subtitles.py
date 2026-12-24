"""Subtitles for the battle voices (build transform; standard library only). In no released patch yet.

    python -X utf8 tools/subtitles.py     # build/narikiri2_en_subtitle_test.gba: every clip shows its own number

Notes: docs/re/engine.md section 12. The lines themselves still have to be written down: tools/voices.py.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import vwf  # noqa: E402
from thumb import assemble  # noqa: E402
from voices import Voices  # noqa: E402

BASE = 0x08000000
BLOCK = (0x7FE400, 0x800000)  # end padding, see docs/re/engine.md section 8
NEAR = (0x1670, 0x16D8)       # freed renderer body, after the stubs of tools/qol.py
RECORD = 6                    # bytes: {sound, text offset, width in tiles, frames}
MARGIN = 4                    # pixels each side of the text
LONGEST = 26 * 8 - 2 * MARGIN
EXTRA_FRAMES, LEAST_FRAMES = 20, 45  # a line stays a little longer than its clip
SITES = (
    (0x05F92, "0004074a", "bl sound_near"),   # start a sound
    (0x0051E, "01f0ebfc", "bl frame_near"),   # once a frame, before the text layer is uploaded
)
NEAR_CODE = """
sound_near:
    ldr r3, =sound
    bx r3
frame_near:
    ldr r3, =frame
    bx r3
.pool
"""


def records(voices: Voices, lines: dict[int, str]) -> bytes:
    """lines: first sound number of a clip -> English. Clips without a line stay silent on screen."""
    entries = []
    for clip, numbers in voices.clips.items():
        text = lines.get(numbers[0])
        if text:
            entries += [(number, clip, text) for number in numbers]
    entries.sort()
    head, texts, places = b"", b"", {}
    text_at = RECORD * len(entries) + 2
    for number, clip, text in entries:
        fitted = vwf.wrap(text, LONGEST)
        if len(fitted) != 1:
            raise ValueError(f"subtitle {number} is too long: {text}")
        width = (fitted[0][1] + 2 * MARGIN + 7) // 8
        frames = max(LEAST_FRAMES, round(voices.seconds(clip) * 60) + EXTRA_FRAMES)
        if text not in places:
            places[text] = text_at + len(texts)
            texts += text.encode("ascii") + b"\0"
        head += struct.pack("<HHBB", number, places[text], width, frames)
    data = head + bytes(2) + texts
    return data + bytes(-len(data) % 4)


def apply(rom: bytearray, log, lines: dict[int, str]) -> None:
    if any(rom[BLOCK[0]:BLOCK[1]]):
        raise ValueError("the free area is not empty")
    data = records(Voices(log.original), lines)
    code, labels = assemble((ROOT / "asm/subtitles.s").read_text(encoding="utf-8"), BASE + BLOCK[0] + len(data),
                            {"RECORDS": BASE + BLOCK[0]})
    if len(data) + len(code) > BLOCK[1] - BLOCK[0]:
        raise ValueError("the subtitles overflow their block")
    log.put(rom, BLOCK[0], data + code, "subtitles.block")
    near, stubs = assemble(NEAR_CODE, BASE + NEAR[0], {name: labels[name] | 1 for name in ("sound", "frame")})
    if NEAR[0] + len(near) > NEAR[1]:
        raise ValueError("the near code overflows")
    log.put(rom, NEAR[0], near, "subtitles.near")
    for offset, original, text in SITES:
        patch, _ = assemble(text, BASE + offset, stubs)
        log.put(rom, offset, patch, f"subtitles.{offset:06x}", assert_orig=bytes.fromhex(original))


def main() -> None:
    import build

    source = build.load_clean()
    lines = {numbers[0]: f"Voice clip {numbers[0]}" for numbers in Voices(source).clips.values()}
    target, _ = build.build_image(source, (*build.QOL_TRANSFORMS, lambda rom, log: apply(rom, log, lines)))
    path = build.OUTPUT_DIR / "narikiri2_en_subtitle_test.gba"
    path.write_bytes(target)
    print(f"{path.relative_to(ROOT)}: {len(lines)} clips numbered")


if __name__ == "__main__":
    main()
