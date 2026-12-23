"""Relative resource tables and baked-graphics resource reader (Phase 1D/1E/3 foundation).

Three tables, each: u32 count at base, then count u32 offsets relative to base:
  0x3768F8 (20 entries)  title palettes/logo/prompts/Namco logo
  0x380F08 (135 entries) map labels/hints and misc map assets
  0x3A7ADC (87 entries)  menu atlases, hint strips, prompts, battle palettes
Verified on the clean dump: all counts match, starts are ascending, 229 entries decompress as
LZ77/RL (including the two JP-original RL streams with a legal <=3-byte final overshoot), and 13
entries are raw RGB555 palette blocks.
"""
from __future__ import annotations

import struct

from gba_compress import LZ77, RL, decompress, read_header

TABLES = ((0x3768F8, 20), (0x380F08, 135), (0x3A7ADC, 87))


class ResourceError(ValueError):
    """Invalid resource table or resource stream."""


def table_entries(rom: bytes, base: int) -> list[dict]:
    if base + 4 > len(rom):
        raise ResourceError(f"table 0x{base:X} outside ROM")
    count = struct.unpack_from("<I", rom, base)[0]
    expected = dict(TABLES).get(base)
    if expected is not None and count != expected:
        raise ResourceError(f"table 0x{base:X} count {count} != expected {expected}")
    if base + 4 + 4 * count > len(rom):
        raise ResourceError(f"table 0x{base:X} entries outside ROM")
    offsets = struct.unpack_from(f"<{count}I", rom, base + 4)
    entries = []
    for index, offset in enumerate(offsets):
        start = base + offset
        if not 0 < start < len(rom):
            raise ResourceError(f"table 0x{base:X} entry {index} start 0x{start:X} outside ROM")
        entries.append({"table": base, "index": index, "offset": offset, "start": start})
    if [entry["start"] for entry in entries] != sorted(entry["start"] for entry in entries):
        raise ResourceError(f"table 0x{base:X} starts are not ascending")
    return entries


def is_compressed(rom: bytes, start: int) -> bool:
    return start < len(rom) and rom[start] in (LZ77, RL)


def read_resource(rom: bytes, start: int, end: int | None = None) -> dict:
    """Return {'kind': 'lz77'|'rl'|'raw', 'data': bytes, 'size': int, 'header_size': int}.

    For raw resources, data is rom[start:end] (end required).
    """
    if not is_compressed(rom, start):
        if end is None:
            raise ResourceError(f"raw resource 0x{start:X} needs an end bound")
        return {"kind": "raw", "data": rom[start:end], "size": end - start, "header_size": 0}
    kind, size = read_header(rom[start:start + 4])
    limit = end if end is not None else len(rom)
    data = decompress(rom[start:limit])
    if len(data) != size:
        raise ResourceError(f"resource 0x{start:X} decoded size mismatch")
    return {"kind": "lz77" if kind == LZ77 else "rl", "data": data, "size": size, "header_size": 4}


def all_entries(rom: bytes) -> list[dict]:
    entries = []
    for base, _ in TABLES:
        entries.extend(table_entries(rom, base))
    return entries


def resource_end(rom: bytes, entries: list[dict], position: int) -> int:
    """Best-known end bound for a resource: next start in the same table, else next table start."""
    entry = entries[position]
    same = [e for e in entries if e["table"] == entry["table"]]
    idx = same.index(entry)
    if idx + 1 < len(same):
        return same[idx + 1]["start"]
    later = sorted({base for base, _ in TABLES if base > entry["table"]})
    if later:
        return later[0]
    # Last entry of the last table is the 512-byte RGB555 palette at 0x3AD8F0 (ends 0x3ADAF0).
    return 0x3ADAF0
