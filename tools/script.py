"""Put the English script into the ROM (build transform; standard library only).

script/source.tsv is the Japanese (generated), script/en/*.tsv our English. A string without English stays Japanese.
Text is laid out here, not by the game: event text is rewrapped and split into two-line pages with the letter widths of
tools/vwf.py. Strings go back into the space the replaced Japanese strings occupied; every pointer site is checked.
"""
from __future__ import annotations

import bisect
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import vwf  # noqa: E402

BASE = 0x08000000
CODE_END = 0xAC000
PAGE_LINES = 2
ARROW = 212  # the prompt arrow starts here on the last line of the box
LEFTOVER = 90  # pixels: a sentence does not leave less than this for its last page
JOINTS = {"and", "but", "or", "so", "that", "who", "which", "because", "when", "if", "with", "for", "to", "in", "of",
          "on", "at", "from", "by", "as", "than", "until", "even"}
# Words that belong to what follows: a page does not end on one of them.
CARRIED = {"a", "an", "the", "in", "of", "from", "for", "to", "at", "on", "with", "by", "about", "into", "and", "or", "but",
           "that", "because", "my", "your", "their", "our", "its"}
FONT, FIRST_KANJI = 0x0AC3F4, 671  # symbols, kana, Latin, Greek and Cyrillic come first
# Names drawn by the 8x8 renderer: (first site, stride, count).
COMPACT_TABLES = ((0x2B2CAC, 0x14, 157), (0x2B5810, 0x40, 201), (0x2BF4D4, 0x34, 165), (0x374A38, 0x14, 232),
                  (0x375D40, 4, 58), (0x2C5334, 0x28, 22), (0x2C7B60, 8, 13), (0x3AE0C0, 4, 0x600 // 4))
# Tall 8x8 lists drawn from code: the button settings and the characters of the name-entry grid.
LISTS = (0x10A70, 0x3A7A5C, 0x3A7A60)
# Text shown whole in a box that cannot turn a page: item and arte descriptions.
FIXED_TABLES = ((0x2B2CBC, 0x14, 157), (0x374A40, 0x14, 232))
ARTE_TAIL = "TP: 99 Thunder"  # what the artes menu writes behind a description
# Widest value, in pixels, that the game can put in place of each token.
TOKEN_WIDTHS = {"@B": 44, "@G": 44, "@C": 74, "@c": 74, "@T": 74, "@t": 74, "@M": 44, "@I": 100, "@i": 100, "@E": 90,
                "@e": 90, "@D": 128, "@d": 128, "@F": 187, "@f": 187, "@N": 14, "@n": 14, "@R": 60, "@r": 60, "%s": 100,
                "%h": 0, "%0t": 0}
EVENT_PAGE, EVENT_TURN = re.compile(r"(@[PLKS])"), {"@P": 1, "@L": 1, "@K": 0, "@S": 0}
TOKEN = re.compile(r"@[A-Za-z]|%[0-9]*[a-z]")


HANDLED = {"2bf484", "2bf48c", "2bf490", "2bf498",  # honorifics, emptied by tools/events.py
           "2bf4a8", "2bf4b4"}  # default player names, replaced there


class ScriptError(ValueError):
    pass


def read_layer(path: Path) -> list[list[str]]:
    rows = []
    header, *lines = path.read_text(encoding="utf-8").split("\n")
    for number, line in enumerate(lines, 2):
        if not line or line.startswith("#"):
            continue
        row = line.split("\t")
        if len(row) != len(header.split("\t")):
            raise ScriptError(f"{path.name}:{number}: {len(row)} columns")
        rows.append(row)
    return rows


def unescape(text: str) -> str:
    """`\\n` is a newline and `\\s` a space, for the ones an editor would trim."""
    return text.replace("\\n", "\n").replace("\\s", " ")


def load() -> tuple[dict[str, dict], dict[str, str]]:
    source = {key: {"kind": kind, "sites": [int(site, 16) for site in sites.split(",")], "jp": unescape(jp)}
              for key, kind, sites, jp in read_layer(ROOT / "script/source.tsv") if key not in HANDLED}
    english, seen = {}, {}
    for path in sorted((ROOT / "script/en").glob("*.tsv")):
        for key, en in read_layer(path):
            if key in seen:
                raise ScriptError(f"{key} is in both {seen[key]} and {path.name}")
            seen[key] = path.name
            english[key] = unescape(en)
    for key in english:
        target, _, site = key.partition("@")
        if target not in source or site and int(site, 16) not in source[target]["sites"]:
            raise ScriptError(f"{key} is not in source.tsv")
    return source, english


def in_tables(site: int, tables) -> bool:
    return any(first <= site < first + stride * count and (site - first) % stride == 0 for first, stride, count in tables)


def consumer(sites: list[int], text: str) -> str:
    """compact (8x8 names), fixed (one box, no paging), event (@ codes page it) or template (% codes page it)."""
    if any(site in LISTS or in_tables(site, COMPACT_TABLES) for site in sites):
        return "compact"
    if any(in_tables(site, FIXED_TABLES) for site in sites):
        return "fixed"
    if "%" in text and re.search(r"%[0-9]*[a-z]", text):
        return "template"
    if re.search(r"@[A-Za-z]", text) or not any(site < CODE_END or 0x3A4000 <= site < 0x3B0000 for site in sites):
        return "event"
    return "template"


def width(word: str) -> int:
    advances = vwf.widths()
    total, at = 0, 0
    for match in TOKEN.finditer(word):
        total += sum(advances.get(ch, 12) for ch in word[at:match.start()])
        token = match[0]
        digits = re.fullmatch(r"%0?([0-9]*)[dgx]", token)
        total += int(digits[1] or 4) * advances["0"] if digits else TOKEN_WIDTHS.get(token, 0)
        at = match.end()
    return total + sum(advances.get(ch, 12) for ch in word[at:])


def measure(words: list[str], line: int = vwf.LINE) -> tuple[int, int]:
    """Number of lines, and where the pen stands on the last one."""
    lines, pen = 1, 0
    for word in words:
        size = width(word)
        if pen and pen + vwf.SPACE + size - 1 > line:
            lines, pen = lines + 1, size
        else:
            pen += (vwf.SPACE if pen else 0) + size
    return lines, pen


def count_lines(words: list[str], line: int = vwf.LINE) -> int:
    return measure(words, line)[0]


def fits_page(text: str) -> bool:
    """At most PAGE_LINES lines, and a last line that does not run under the prompt arrow."""
    lines = [measure(line.split(" ")) for line in text.split("\n")]
    return sum(n for n, _ in lines) < PAGE_LINES or sum(n for n, _ in lines) == PAGE_LINES and lines[-1][1] <= ARROW


def clear_arrow(text: str) -> str:
    """Move the last word of a single full line down, away from the arrow (it can come after a line already shown)."""
    if measure(text.split(" "))[1] <= ARROW or "\n" in text or " " not in text or count_lines(text.split(" ")) > 1:
        return text
    return "\n".join(text.rsplit(" ", 1))


def bind_notes(words: list[str]) -> str:
    """Join words; break the line by hand before a word with a symbol, which the game would wrap away from its word."""
    text = words[0]
    for at in range(1, len(words)):
        turns = not words[at].isascii() and count_lines(words[:at + 1]) > count_lines(words[:at])
        text += ("\n" if turns else " ") + words[at]
    return text


def no_leftover(words: list[str], fit: int) -> int:
    """Where to turn the page inside a sentence so that its last page is not one or two lone words."""
    if width(" ".join(words[fit:])) >= LEFTOVER:
        return fit
    places = [at for at in range(1, fit) if width(" ".join(words[:at])) >= vwf.LINE * 3 // 4
              and width(" ".join(words[at:])) >= LEFTOVER and fits_page(" ".join(words[at:]))]
    commas = [at for at in places if words[at - 1].endswith(",")]
    places = [at for at in places if count_lines(words[:at]) >= PAGE_LINES]
    joints = [at for at in places if words[at].lower() in JOINTS]
    return (commas or joints or places or [fit])[-1]


def split_pages(text: str) -> list[str]:
    """Split running text into pages of at most PAGE_LINES lines, at the end of a sentence where that leaves a full line."""
    words, pages = text.split(), []
    while words:
        fit = len(words)
        while fit > 1 and not fits_page(" ".join(words[:fit])):
            fit -= 1
        if fit < len(words):
            ends = [at for at in range(1, fit + 1) if re.search(r"[.!?~♪]['\")]*$", words[at - 1])
                    and count_lines(words[:at] + ["m" * 6]) >= PAGE_LINES]
            fit = ends[-1] if ends else no_leftover(words, fit)
            while fit > 2 and words[fit - 1].lower() in CARRIED:
                fit -= 1
        pages.append(clear_arrow(bind_notes(words[:fit])))
        words = words[fit:]
    return pages


def lay_out_event(text: str) -> str:
    """Reflow each stretch between page turns; add @P where a stretch needs more than one page."""
    parts, out, page = EVENT_PAGE.split(text), "", []
    pending = ""  # text already on the current page: after @S the line goes on, after @K a new one starts
    for part in parts:
        if part in EVENT_TURN:
            out += part
            pending = "" if EVENT_TURN[part] else pending and pending + ("\n" if part == "@K" else " ")
            continue
        body = " ".join(part.split())
        if not body:
            continue
        lead = " " if pending[-1:] == " " else ""
        whole = pending + body
        if pending and (not fits_page(whole) or clear_arrow(whole) != whole):
            out, pending, lead = re.sub("@[KS]$", "", out) + "@P", "", ""
        if pending:
            out += lead + body
            pending = whole
            continue
        pages = split_pages(body)
        out += "@P".join(pages)
        pending = pages[-1]
    return re.sub(r"(@P)+(?=@P)", "", out)


def lay_out_template(text: str) -> tuple[str, bool]:
    """Keep the author's line breaks; turn the page with %k%l where the template already waits for a button."""
    can_turn, fits, out = "%k" in text, True, []
    parts = re.split(r"(%k%l|%l%k|%k|%l)", text)
    for page, after in zip(parts, [*parts[1:], ""]):
        if page in ("%k", "%l", "%k%l", "%l%k") or not page.strip():
            out.append(page)
            continue
        if sum(count_lines(line.split(" ")) for line in page.strip("\n").split("\n")) <= PAGE_LINES and (
                "%k" not in after or fits_page(page.strip("\n"))):
            out.append(clear_arrow(page) if "%k" in after else page)
        elif can_turn:
            out.append("%k%l".join(split_pages(page)))
        else:
            fits = False
            out.append(page)
    return "".join(out), fits


def lay_out(sites: list[int], text: str) -> tuple[str, str, bool]:
    use, fits = consumer(sites, text), True
    if use == "event":
        text = lay_out_event(text)
    elif use == "template":
        text, fits = lay_out_template(text)
    elif use == "fixed":
        text = " ".join(text.split())
        words = text.split()
        if any(in_tables(site, FIXED_TABLES[1:]) for site in sites):  # 0x08013DBC adds a line break after short ones
            tail = ARTE_TAIL.split()
            fits = count_lines(words) + count_lines(tail) <= PAGE_LINES if len(text) <= 35 else \
                count_lines(words + tail) <= PAGE_LINES
        else:
            fits = count_lines(words) <= PAGE_LINES
    return use, text, fits


def encode(text: str, key: str) -> bytes:
    out = bytearray()
    for ch in text:
        if ch == "\n" or " " <= ch <= "~":
            out += ch.encode("ascii")
        elif ch in "♪←→↑↓○×△□★☆♂♀":
            out += ch.encode("cp932")
        else:
            raise ScriptError(f"{key}: {ch!r} has no English glyph")
    return bytes(out) + b"\0"


class Space:
    """Free byte ranges, smallest that fits first."""

    def __init__(self, ranges):
        self.free = sorted((high - low, low) for low, high in ranges if high > low)

    def take(self, size: int) -> int | None:
        at = bisect.bisect_left(self.free, (size, 0))
        if at == len(self.free):
            return None
        length, low = self.free.pop(at)
        if length > size:
            bisect.insort(self.free, (length - size, low + size))
        return low


def merge(ranges) -> list[tuple[int, int]]:
    out = []
    for low, high in sorted(ranges):
        if out and low <= out[-1][1]:
            out[-1] = (out[-1][0], max(high, out[-1][1]))
        else:
            out.append((low, high))
    return out


def slot(rom: bytes, target: int) -> tuple[int, int]:
    """A string's bytes and the zero padding up to the next 4-byte boundary."""
    end = rom.index(b"\0", target) + 1
    while end % 4 and rom[end] == 0:
        end += 1
    return target, end


def spare_glyphs(original: bytes, kept: list[str]) -> list[tuple[int, int]]:
    """Cells of the 16x16 font that hold kanji no remaining Japanese string uses."""
    used = set()
    for key in kept:
        at = int(key, 16)
        while original[at]:
            lead = original[at]
            if 0x80 <= lead <= 0x9F or lead > 0xDF:
                used.add((lead - (0x81 if lead <= 0x87 else 0x85)) * 192 + original[at + 1] - 0x40)
                at += 1
            at += 1
    return merge((FONT + 32 * index, FONT + 32 * index + 32) for index in range(FIRST_KANJI, 3840) if index not in used)


def apply(rom: bytearray, log) -> dict:
    original = bytes(log.original)
    source, english = load()
    pieces, freed, untranslated = {}, [], []
    for key, row in source.items():
        target, places = int(key, 16), {}
        for site in row["sites"]:
            en = english.get(f"{key}@{site:x}", english.get(key))
            if en is not None:
                places.setdefault(en, []).append(site)
        if sum(map(len, places.values())) < len(row["sites"]):
            untranslated.append(key)
            if not places:
                continue
        else:
            freed.append(slot(original, target))
        for en, sites in places.items():
            _, text, _ = lay_out(sites, en)
            pieces.setdefault(encode(text, key), []).extend((site, target) for site in sites)
    # A Japanese string that stays must keep its bytes, even inside a replaced one.
    kept = merge(slot(original, int(key, 16)) for key in untranslated)
    ranges = merge(freed)
    for low, high in kept:
        ranges = [part for start, end in ranges
                  for part in ((start, min(end, low)), (max(start, high), end)) if part[1] > part[0]]
    space = Space([*ranges, *spare_glyphs(original, untranslated)])
    homeless = 0
    for data in sorted(pieces, key=len, reverse=True):
        at = space.take(len(data))
        if at is None:
            homeless += len(data)
            continue
        log.put(rom, at, data, f"text.{pieces[data][0][1]:06x}")
        for site, target in pieces[data]:
            log.put(rom, site, struct.pack("<I", BASE + at), "text.pointer", assert_orig=struct.pack("<I", BASE + target))
    if homeless:
        raise ScriptError(f"the script is {homeless} bytes too long")
    return {"strings": len(pieces), "untranslated": untranslated, "left": sum(size for size, _ in space.free)}


if __name__ == "__main__":
    source, english = load()
    missing = [key for key, row in source.items()
               if key not in english and not all(f"{key}@{site:x}" in english for site in row["sites"])]
    print(f"{len(source)} strings, {len(source) - len(missing)} in English, {len(missing)} still Japanese")
    print(f"Japanese characters left: {sum(len(source[key]['jp']) for key in missing)}")
    bad = 0
    for key, en in english.items():
        target, _, site = key.partition("@")
        use, text, fits = lay_out([int(site, 16)] if site else source[target]["sites"], en)
        encode(text, key)
        if not fits:
            bad += 1
            if "--long" in sys.argv:
                print(f"too long ({use}) {key}: {en!r}")
    print(f"{bad} strings do not fit their box")
