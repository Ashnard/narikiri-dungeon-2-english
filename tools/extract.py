"""Write the Japanese script the build reads (a generated file; never edit it by hand).

    python -X utf8 tools/extract.py            # script/source.tsv from the clean ROM
    python -X utf8 tools/extract.py --check    # fail if source.tsv is stale

script/source.tsv   id, kind (full/compact), pointer sites, Japanese. The id is the string's ROM offset in hex.
script/en/*.tsv     id, English translated from it for this project.
An English id may be `id@site` when one Japanese string needs different English in one place.
Newlines are \\n. Columns are split on tabs only: quotes are plain text.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from inventory import escape_tsv, scan  # noqa: E402

SOURCE = ROOT / "script/source.tsv"
CODE_END = 0xAC000
# Pointer sites are literal pools in code or tables. The rest of the ROM is sound, graphics and maps, where a word that
# looks like a pointer is a coincidence.
SITE_RANGES = ((0, CODE_END), (0x2B0000, 0x380F08), (0x3A4000, 0x3AF000), (0x734000, 0x73C000), (0x7BC000, 0x7C4000),
               (0x7F0000, 0x7FA628))
# Binary data that happens to decode: soft-float and sound constants, sprite pointers, and the records listed at 0x374990.
NOT_TEXT = {0x302D14, 0x3059D0, 0x313554, 0x31355C, 0x374568, 0x3746D8, 0x37621C}
# Strings right after a byte table, so neither a zero nor a pointer comes before them.
AFTER_BYTES = {0x2B8A4C, 0x2C4840, 0x2C49E0, 0x3125F4, 0x312BF8}
# The second range lists the Japanese signs that may not start a line (0x0809A968).
NOT_SITES = {*range(0x374990, 0x374A38), *range(0x7F21B0, 0x7F2220)}


def real_strings(rom: bytes) -> list[dict]:
    """Inventory rows whose target starts a string: 4-aligned after a zero byte or a pointer, or referenced from code."""
    rows = []
    for row in scan(rom):
        if row["target"] in NOT_TEXT:
            continue
        sites = [site for site in row["sites"]
                 if site not in NOT_SITES and any(low <= site < high for low, high in SITE_RANGES)]
        before = rom[row["target"] - 1]  # 8 is the top byte of a ROM address: the string follows a pointer table
        starts = row["target"] % 4 == 0 and (before in (0, 8) or row["target"] in AFTER_BYTES
                                             or any(site < CODE_END for site in sites))
        if sites and starts:
            rows.append({**row, "sites": sites})
    return rows


def source_text(rows: list[dict]) -> str:
    lines = ["id\tkind\tsites\tjp"]
    lines += [f"{row['target']:06x}\t{row['kind']}\t{','.join(f'{site:x}' for site in row['sites'])}\t{escape_tsv(row['jp'])}"
              for row in rows]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rom = (ROOT / "rom/narikiri2.gba").read_bytes()
    rows = real_strings(rom)
    text = source_text(rows)
    if args.check:
        raise SystemExit(0 if SOURCE.read_text(encoding="utf-8") == text else "script/source.tsv is stale")
    SOURCE.parent.mkdir(exist_ok=True)
    SOURCE.write_text(text, encoding="utf-8", newline="\n")
    print(f"{SOURCE.relative_to(ROOT)}: {len(rows)} strings")


if __name__ == "__main__":
    main()
