"""Decode the two Japanese text encodings used by Narikiri Dungeon 2 (AN9J).

Verified against the clean ROM in Phase 1:
  * full text  - null-terminated CP932 with ASCII controls/placeholders;
  * compact text - one-byte kana codes expanded through four 16-bit conversion
    tables in ROM (0x0CADA4 ASCII, 0x0CAE64/0x0CAEE0 kana mode 0 and marks,
    0x0CAF18/0x0CAF94 kana mode 1 and marks), with 0x12 switching kana mode.

`decode_compact` implements the table walk described by the public Korean ND2
reverse-engineering notes; examples were checked against known item names in
our dump (e.g. ITEM_001 -> アースブレイド).
"""
from __future__ import annotations

import struct

ROM_BASE = 0x08000000
ASCII_TABLE = 0x0CADA4
KANA0_TABLE = 0x0CAE64
KANA0_MARK_TABLE = 0x0CAEE0
KANA1_TABLE = 0x0CAF18
KANA1_MARK_TABLE = 0x0CAF94


class TextDecodeError(ValueError):
    """Raised when bytes cannot be decoded by the selected codec."""


def _table_halfword(rom: bytes, offset: int, index: int) -> int:
    position = offset + index * 2
    if position < 0 or position + 2 > len(rom):
        raise TextDecodeError(f"conversion table read out of ROM at 0x{position:X}")
    little = struct.unpack_from("<H", rom, position)[0]
    # The renderer loads a little-endian halfword and uses its low byte first.
    return (little & 0xFF) << 8 | little >> 8


def _game_glyph_bytes(code: int) -> bytes:
    """Return the CP932 two-byte sequence for a non-Hangul game glyph code.

    Game codes 0x81..0x87 and 0x89..0xFF index the font as
    (lead - 0x81 or lead - 0x85) * 192 + trail - 0x40. Japanese glyphs keep
    their CP932 byte spelling, so decoding the two bytes as CP932 yields the
    character. The Korean patch reuses indexes >= 671 for Hangul; those do not
    occur in the Japanese ROM text we decode here.
    """
    lead, trail = code >> 8, code & 0xFF
    if 0x81 <= lead <= 0x87:
        adjusted = lead - 0x81
    elif 0x88 <= lead <= 0xFF:
        adjusted = lead - 0x85
    else:
        raise TextDecodeError(f"0x{code:04X} is not a double-byte game glyph code")
    glyph = adjusted * 192 + trail - 0x40
    if glyph < 0:
        raise TextDecodeError(f"0x{code:04X} indexes before the font")
    raw = bytes((lead, trail))
    try:
        return raw.decode("cp932").encode("cp932")
    except UnicodeError as error:
        raise TextDecodeError(f"game glyph 0x{code:04X} is not a Japanese CP932 glyph") from error


def _glyph_character(rom: bytes, code: int) -> str:
    lead, trail = code >> 8, code & 0xFF
    if 0x81 <= lead <= 0x87:
        adjusted = lead - 0x81
    elif 0x88 <= lead <= 0xFF:
        adjusted = lead - 0x85
    else:
        raise TextDecodeError(f"0x{code:04X} is not a double-byte game glyph code")
    glyph = adjusted * 192 + trail - 0x40
    if glyph < 0:
        raise TextDecodeError(f"0x{code:04X} indexes before the font")
    try:
        return bytes((lead, trail)).decode("cp932")
    except UnicodeDecodeError as error:
        raise TextDecodeError(f"game glyph 0x{code:04X} is not a CP932 glyph") from error


def decode_compact(rom: bytes, raw: bytes) -> str:
    """Decode a compact (one-byte kana + conversion table) string to Unicode."""
    result: list[str] = []
    position = 0
    mode = 0
    while position < len(raw):
        value = raw[position]
        if value == 0x12:
            mode = 1 - mode
            position += 1
            continue
        if value == 0x0A:
            result.append("\n")
            position += 1
            continue
        if 0x20 <= value <= 0x7E:
            code = _table_halfword(rom, ASCII_TABLE, value - 0x20)
            result.append(_glyph_character(rom, code))
            position += 1
            continue
        if 0xA1 <= value <= 0xDF:
            next_value = raw[position + 1] if position + 1 < len(raw) else None
            base = KANA1_TABLE if mode else KANA0_TABLE
            marks = KANA1_MARK_TABLE if mode else KANA0_MARK_TABLE
            if next_value == 0xDE:
                if value == 0xB3:
                    code = _table_halfword(rom, KANA0_TABLE, 0x19)
                else:
                    code = _table_halfword(rom, marks, value - 0xB6)
                consumed = 2
            elif next_value == 0xDF:
                code = _table_halfword(rom, marks, value - 0xBB)
                consumed = 2
            else:
                code = _table_halfword(rom, base, value - 0xA1)
                consumed = 1
            result.append(_glyph_character(rom, code))
            position += consumed
            continue
        if 0x80 <= value <= 0x9F or value > 0xDF:
            if position + 1 >= len(raw):
                raise TextDecodeError("truncated double-byte character in compact text")
            code = value << 8 | raw[position + 1]
            result.append(_glyph_character(rom, code))
            position += 2
            continue
        raise TextDecodeError(f"unsupported compact byte 0x{value:02X} at {position}")
    return "".join(result)


def decode_full(raw: bytes) -> str:
    """Decode CP932 full text, escaping non-printable controls as [XX]."""
    body = raw.split(b"\0", 1)[0]
    try:
        text = body.decode("cp932")
    except UnicodeDecodeError as error:
        raise TextDecodeError(str(error)) from error
    out = []
    for ch in text:
        code = ord(ch)
        if ch == "\n":
            out.append(ch)
        elif code < 0x20 or code == 0x7F:
            out.append(f"[{code:02X}]")
        else:
            out.append(ch)
    return "".join(out)


def looks_compact(raw: bytes) -> bool:
    """True when raw is plausible compact half-width kana text."""
    body = raw.split(b"\0", 1)[0]
    if not body:
        return False
    allowed = all(b in (0x0A, 0x12, 0xDE, 0xDF) or 0x20 <= b <= 0xDF for b in body)
    return allowed and any(0xA1 <= b <= 0xDF for b in body)


def decode_any(rom: bytes, raw: bytes) -> tuple[str, str]:
    """Return (kind, text): 'full' for CP932 text, 'compact' for kana-table text."""
    body = raw.split(b"\0", 1)[0]
    full_error = None
    if not looks_compact(body):
        try:
            return "full", decode_full(body)
        except TextDecodeError as error:
            full_error = error
    else:
        try:
            return "compact", decode_compact(rom, body)
        except TextDecodeError as compact_error:
            # Some full-text strings mix ASCII and half-width kana; fall back to CP932.
            try:
                return "full", decode_full(body)
            except TextDecodeError:
                raise compact_error
    try:
        return "compact", decode_compact(rom, body)
    except TextDecodeError:
        raise full_error if full_error is not None else TextDecodeError("undecodable text")
