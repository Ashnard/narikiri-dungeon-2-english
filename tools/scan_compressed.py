"""Locate and validate GBA BIOS LZ77/RL compressed streams in a 4-aligned ROM scan.

A candidate is kept only when decompress() succeeds and the decoded output is non-empty. This is
an inventory aid (e.g. for graphics resources), not proof that every hit is a resource boundary.

Usage: python -X utf8 tools/scan_compressed.py [--start 0x370000] [--end 0x3B0000]
Out:   work/re/compressed_streams.tsv
"""
from __future__ import annotations

import argparse
import collections
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from gba_compress import CompressionError, HuffmanError, LZ77, RL, decompress, read_header  # noqa: E402

DEFAULT_OUT = ROOT / "work/re/compressed_streams.tsv"


def scan(rom: bytes, start: int, end: int, max_size: int = 0x80000):
    rows = []
    for off in range(start, min(end, len(rom)), 4):
        kind = rom[off]
        if kind not in (LZ77, RL):
            continue
        size = int.from_bytes(rom[off + 1:off + 4], "little")
        if not 4 <= size <= max_size:
            continue
        try:
            plain = decompress(rom[off:off + size * 2 + 64])
        except (CompressionError, HuffmanError):
            continue
        rows.append({"offset": off, "kind": kind, "size": size, "head": plain[:16].hex()})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", type=Path, default=ROOT / "rom/narikiri2.gba")
    parser.add_argument("--start", type=lambda s: int(s, 0), default=0x370000)
    parser.add_argument("--end", type=lambda s: int(s, 0), default=0x3B0000)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    rom = args.rom.read_bytes()
    rows = scan(rom, args.start, args.end)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as f:
        print("offset\ttype\tplain_size\thead", file=f)
        for row in rows:
            print(f"{row['offset']:06x}\t{row['kind']:02x}\t{row['size']}\t{row['head']}", file=f)
    print("valid streams:", len(rows), "by type:", dict(collections.Counter(f"0x{r['kind']:02x}" for r in rows)))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
