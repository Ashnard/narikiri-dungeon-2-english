"""Phase 1 inventory: every 4-aligned GBA pointer target that decodes as JP text.

This is a candidate inventory, not write authority. It reports:
  target offset, all pointer sites, which pointer sites are 4-aligned,
  guessed encoding (full = CP932, compact = one-byte kana tables),
  raw byte length, and decoded Japanese with newlines escaped.

Run: python -X utf8 tools/inventory.py
Out: work/re/pointer_candidates.tsv (+ summary on stdout).
"""
from __future__ import annotations

import argparse
import collections
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from game_text import TextDecodeError, decode_any  # noqa: E402

ROM_BASE = 0x08000000
DEFAULT_ROM = ROOT / "rom/narikiri2.gba"
DEFAULT_OUT = ROOT / "work/re/pointer_candidates.tsv"
# Text-like means kana/kanji, full-width forms, or Japanese/CJK punctuation.
# Punctuation-only lines ("……", "！？", "『』") are real text and must not be
# dropped just because they contain no kana or kanji.
JAPANESE = re.compile(r"[\u2026\u3000-\u303f\u3040-\u30ff\u4e00-\u9fff\uff00-\uffef]")
CONTROL_ESCAPE = re.compile(r"\[[0-9A-F]{2}\]")
# First-pass text band. Verified real text at 0x280000..0x37FFFF; pages below
# 0x28 and above 0x37 hold binary false positives that happen to decode. A
# candidate outside this band must be added with a reason, never silently.
TEXT_BAND = (0x280000, 0x380000)
OUTSIDE_BAND = {0x0CAD90}  # the hardware check's error message, between the font tables


def scan(rom: bytes, limit: int = 4096):
    refs: dict[int, list[int]] = collections.defaultdict(list)
    for site in range(0, len(rom) - 3, 4):
        pointer = struct.unpack_from("<I", rom, site)[0]
        if ROM_BASE <= pointer < ROM_BASE + len(rom):
            refs[pointer - ROM_BASE].append(site)
    rows = []
    for target, sites in sorted(refs.items()):
        if not TEXT_BAND[0] <= target < TEXT_BAND[1] and target not in OUTSIDE_BAND:
            continue
        end = rom.find(b"\0", target, min(target + limit, len(rom)))
        if end < 0:
            continue
        raw = rom[target:end]
        if not raw:
            continue
        try:
            kind, text = decode_any(rom, raw)
        except TextDecodeError:
            continue
        if not JAPANESE.search(text):
            continue
        # Plausibility filters before the exact table/consumer audit:
        #  - full text with a low control byte other than LF is binary noise;
        #  - one-byte compact candidates are almost always random 0xDE/0xDF
        #    bytes, not one-character names (there are 977 of them, nearly all
        #    decoding to the dakuten mark glyph). Real short compact names have
        #    at least two stored bytes and are kept.
        if kind == "full" and CONTROL_ESCAPE.search(text):
            continue
        if kind == "compact" and len(raw) < 2:
            continue
        rows.append({
            "target": target,
            "sites": sites,
            "kind": kind,
            "raw_len": len(raw),
            "jp": text,
        })
    return rows


def escape_tsv(text: str) -> str:
    return text.replace("\\", "\\\\").replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def summary(rows) -> str:
    by_kind = collections.Counter(row["kind"] for row in rows)
    by_page = collections.Counter(row["target"] // 0x10000 for row in rows)
    sites = sum(len(row["sites"]) for row in rows)
    lines = [
        f"candidate targets: {len(rows)}  pointer sites: {sites}  by kind: {dict(by_kind)}",
        "targets by 64K page: " + " ".join(f"{page:02x}:{count}" for page, count in sorted(by_page.items())),
    ]
    return "\n".join(lines)


def write(rows, out: Path):
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        print("target\tpointer_sites\tkind\traw_len\tjp", file=f)
        for row in rows:
            print(
                f"{row['target']:06x}\t{','.join(f'{site:x}' for site in row['sites'])}\t"
                f"{row['kind']}\t{row['raw_len']}\t{escape_tsv(row['jp'])}",
                file=f,
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", type=Path, default=DEFAULT_ROM)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    rom = args.rom.read_bytes()
    rows = scan(rom)
    write(rows, args.out)
    print(summary(rows))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
