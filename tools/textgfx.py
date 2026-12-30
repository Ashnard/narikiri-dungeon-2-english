"""Redraw the game's Japanese text graphics in English (build transform; standard library only).

Sources: graphics/labels.tsv (what each label says), graphics/fonts/*.txt (glyph sheets), graphics/icons.txt.
Addresses, layouts and evidence: docs/re/graphics.md. Preview without an emulator: tools/preview_gfx.py.
"""
from __future__ import annotations

import struct
from pathlib import Path

from gba_compress import compress, decompress, LZ77, RL
from resources import table_entries, read_resource, resource_end, all_entries

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "graphics"
TITLE, MAP, MENU = 0x3768F8, 0x380F08, 0x3A7ADC
PLACE_TABLE, PLACE_FRAMES = 0x2C23B8, (0x380AC4, 0x380D34)
PLACE_IDS = range(9, 52)  # label pieces; only the label table reads them
PLACE_SHAPES = {32: 6, 16: 1, 8: 8}  # width of a 16-pixel-high sprite -> shape code
BATTLE_TILES, BATTLE_ROWS, BATTLE_FIRST = 0x6D7CBC, 0x3AFF88, 6  # sprite n shows tile n + 38
SCREENS, ATLASES = range(5, 22), range(0, 5)
SPARE_TILES = range(576, 640)  # all zero, in no tilemap
SMALL_FONT = (0x0CA3F4, 0x0CABC4)
SMALL_SIGNS = ("elemental", "dark", "light", "lightning", "earth", "water", "wind", "fire")  # tiles F8-FF
# 8x8 repeat of the parchment behind menu text, phase-locked to the screen (sampled from the blank screen 14).
TEXTURE_AT = (14, 16, 16)
# Light, midtone and shadow in each original sprite palette.
MEDAL_COLOURS = {51: (13, 11, 14), 52: (6, 3, 4), 53: (1, 2, 3), 54: (10, 9, 7), 55: (14, 11, 13),
                 56: (7, 8, 5), 57: (8, 9, 11), 58: (15, 6, 8), 67: (15, 6, 8)}
LENS_COLOURS = {".": 0xA1, "#": 0xAF, "s": 0xB1, "y": 0xAB,
                "c": 0xAE, "g": 0xB3, "r": 0xA9, "b": 0xAA}


class GraphicsError(ValueError):
    """A label does not fit, or a source asset is not what the notes say."""


# --- sources -------------------------------------------------------------------------------------------------------

def load_labels(path: Path = SOURCES / "labels.tsv") -> list[tuple[str, str, str, str]]:
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) != 4:
            raise GraphicsError(f"{path.name}:{number}: expected 4 columns, got {len(cells)}")
        rows.append(tuple(cells))
    return rows


def load_pictures(path: Path) -> dict[str, list[str]]:
    pictures, name = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("= "):
            name = line[2:]
            pictures[name] = []
        elif name is not None and line:
            pictures[name].append(line)
    return pictures


class Font:
    """Glyph sheet: every glyph has above + cap + below rows; y 0 is the cap line."""

    def __init__(self, name: str):
        path = SOURCES / "fonts" / f"{name}.txt"
        head = dict(line[1:].split(" ", 1) for line in path.read_text(encoding="utf-8").splitlines()
                    if line.startswith("@"))
        metrics = dict(item.split("=") for item in head["metrics"].split())
        self.name, self.space = name, int(head["space"])
        self.above, self.cap, self.below = (int(metrics[key]) for key in ("above", "cap", "below"))
        self.glyphs = load_pictures(path)
        for ch, rows in self.glyphs.items():
            if len(rows) != self.above + self.cap + self.below or len({len(row) for row in rows}) != 1:
                raise GraphicsError(f"font {name}: bad glyph {ch!r}")

    def draw(self, text: str) -> tuple[set[tuple[int, int]], int]:
        """Ink pixels with x from 0 and the cap line at y 0, plus the text width."""
        ink, x = set(), 0
        for ch in text:
            if ch == " ":
                x += self.space
                continue
            if ch not in self.glyphs:
                raise GraphicsError(f"font {self.name} has no {ch!r} (in {text!r})")
            rows = self.glyphs[ch]
            ink.update((x + dx, dy - self.above) for dy, row in enumerate(rows)
                       for dx, cell in enumerate(row) if cell == "#")
            x += len(rows[0]) + 1
        return ink, max(0, x - 1)


# --- pixels ----------------------------------------------------------------------------------------------------------

def blank(width: int, height: int, colour: int = 0) -> list[list[int]]:
    return [[colour] * width for _ in range(height)]


def paint(image, ink, ink_colour: int, edge_colour: int, corners: bool, what: str, clip_edge: bool = False) -> None:
    """Draw ink with a one-pixel outline. Ink outside the image is always an error; so is a cut outline unless allowed."""
    height, width = len(image), len(image[0])
    around = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (dx or dy) and (corners or not (dx and dy))]
    for x, y in ink:
        if not (0 <= x < width and 0 <= y < height):
            raise GraphicsError(f"{what}: ink at {x},{y} is outside {width}x{height}")
        for dx, dy in around:
            if (x + dx, y + dy) in ink:
                continue
            if 0 <= x + dx < width and 0 <= y + dy < height:
                image[y + dy][x + dx] = edge_colour
            elif not clip_edge:
                raise GraphicsError(f"{what}: outline is cut at {x + dx},{y + dy} ({width}x{height})")
    for x, y in ink:
        image[y][x] = ink_colour


def shift(ink, dx: int, dy: int):
    return {(x + dx, y + dy) for x, y in ink}


def tile_bytes(image, left: int, top: int) -> bytes:
    return bytes(image[top + y][left + x] | image[top + y][left + x + 1] << 4 for y in range(8) for x in range(0, 8, 2))


def pieces_bytes(image, pieces) -> bytes:
    """Tiles of sprite pieces (x, width) in storage order; each piece is the image's full height, row-major."""
    return b"".join(tile_bytes(image, left + tx, ty) for left, width in pieces
                    for ty in range(0, len(image), 8) for tx in range(0, width, 8))


def tile_pixels(data: bytes, index: int) -> tuple[int, ...]:
    raw = data[index * 32:index * 32 + 32]
    return tuple(value for byte in raw for value in (byte & 15, byte >> 4))


def pack_tile(pixels) -> bytes:
    return bytes(pixels[i] | pixels[i + 1] << 4 for i in range(0, 64, 2))


# --- archives ----------------------------------------------------------------------------------------------------------

def pack_stream(raw: bytes) -> bytes:
    """Smaller of RL and VRAM-safe LZ77; both go through the game's own header dispatch."""
    streams = [compress(raw, RL), compress(raw, LZ77)]
    best = min(streams, key=len)
    if decompress(best) != raw:
        raise GraphicsError("compressed stream does not decode to its source")
    return best


class Archive:
    """One relative resource table. Replacements stay inside the bytes of the entries they replace."""

    def __init__(self, source: bytes, base: int):
        self.base = base
        everything = all_entries(source)
        self.entries = [dict(entry, end=resource_end(source, everything, position))
                        for position, entry in enumerate(everything) if entry["table"] == base]
        self.source, self.new = source, {}

    def read(self, index: int) -> bytes:
        entry = self.entries[index]
        return read_resource(self.source, entry["start"], entry["end"])["data"]

    def replace(self, index: int, raw: bytes, same_size: bool = True) -> None:
        if same_size and len(raw) != len(self.read(index)):
            raise GraphicsError(f"resource 0x{self.base:X}:{index}: {len(raw)} bytes, original {len(self.read(index))}")
        self.new[index] = raw

    def write(self, rom: bytearray, log) -> None:
        streams = {index: pack_stream(raw) for index, raw in self.new.items()}
        free, placed = [], {}
        # Merge neighbouring replaced slots, then place the largest streams first.
        for index in sorted(streams):
            start, end = self.entries[index]["start"], self.entries[index]["end"]
            if free and free[-1][1] == start:
                free[-1][1] = end
            else:
                free.append([start, end])
        for index in sorted(streams, key=lambda i: (-len(streams[i]), i)):
            size = (len(streams[index]) + 3) & ~3
            own = self.entries[index]["start"]
            spots = [spot for spot in free if spot[1] - spot[0] >= size]
            if not spots:
                raise GraphicsError(f"resource 0x{self.base:X}:{index}: no room for {size} bytes")
            spot = min(spots, key=lambda s: (s[0] != own, s[1] - s[0], s[0]))
            placed[index], spot[0] = spot[0], spot[0] + size
        for index, start in placed.items():
            log.put(rom, start, streams[index].ljust((len(streams[index]) + 3) & ~3, b"\0"), f"gfx.{self.base:X}.{index}")
            log.put(rom, self.base + 4 + 4 * index, struct.pack("<I", start - self.base), f"gfx.{self.base:X}.{index}.ptr")


# --- label classes ------------------------------------------------------------------------------------------------------

def title_labels(archive: Archive, rows) -> None:
    """The four choices, in the gold, olive and black of PRESS START and on its line."""
    font = Font("title")
    # Pieces are stored right to left, except resource 12 (middle, right, left).
    shapes = {12: (48, ((16, 16), (32, 16), (0, 16))), 13: (64, ((32, 32), (0, 32))),
              14: (64, ((32, 32), (0, 32))), 15: (80, ((64, 16), (32, 32), (0, 32)))}
    for key, _, text in rows:
        width, pieces = shapes[int(key)]
        ink, size = font.draw(text)
        ink = shift(ink, (width - size + 1) // 2, 6)  # the last glyph's empty column does not count
        image = blank(width, 16)
        paint(image, ink, 12, 11, True, f"title {text}")
        for x, y in shift(ink, 0, 1) - ink:
            image[y][x] = 10
        archive.replace(int(key), pieces_bytes(image, pieces))


# Title logo, resource 9: (x, y, width, height, first tile) of its sprites on a canvas whose corner is at screen (24, -4),
# front to back; one palette a layer.
LOGO_RIBBON = ((144, 13, 32, 32, 518), (80, 12, 64, 32, 486), (17, 12, 64, 32, 454))
LOGO_LETTERS = ((160, 32, 32, 64, 422), (128, 32, 32, 64, 390), (96, 32, 32, 64, 358), (64, 32, 32, 64, 326),
                (0, 32, 32, 64, 294), (32, 32, 32, 64, 262))
LOGO_EMBLEM = ((152, 88, 16, 8, 260), (72, 96, 32, 8, 256), (40, 0, 64, 32, 224), (104, 0, 64, 32, 192), (0, 32, 32, 64, 160),
               (32, 32, 32, 64, 128), (64, 32, 32, 64, 96), (96, 32, 32, 64, 64), (128, 32, 32, 64, 32), (160, 24, 32, 64, 0))
LOGO_SIZE = (192, 112)
COPYRIGHT = ((192, 16, 32, 16, 96), (128, 0, 64, 32, 64), (64, 0, 64, 32, 32), (0, 0, 64, 32, 0))  # resource 16
HALO = 6


def read_sprites(raw: bytes, pieces, size) -> list[list[int]]:
    image = blank(*size)
    for left, top, width, height, first in reversed(pieces):
        for tile in range(width * height // 64):
            for i, value in enumerate(tile_pixels(raw, first + tile)):
                x, y = left + tile % (width // 8) * 8 + i % 8, top + tile // (width // 8) * 8 + i // 8
                if value:
                    image[y][x] = value
    return image


def write_sprites(raw: bytearray, pieces, image) -> None:
    """Where two sprites of a layer overlap, both get the picture."""
    for left, top, width, height, first in pieces:
        for tile in range(width * height // 64):
            at = (first + tile) * 32
            raw[at:at + 32] = tile_bytes(image, left + tile % (width // 8) * 8, top + tile // (width // 8) * 8)


def spread(points, radius: float) -> set[tuple[int, int]]:
    reach = range(-int(radius), int(radius) + 1)
    disc = [(dx, dy) for dx in reach for dy in reach if dx * dx + dy * dy <= radius * radius]
    return {(x + dx, y + dy) for x, y in points for dx, dy in disc}


def component(points: set, start) -> set[tuple[int, int]]:
    found, todo = {start}, [start]
    while todo:
        x, y = todo.pop()
        for point in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if point in points and point not in found:
                found.add(point)
                todo.append(point)
    return found


def logo_layers(raw: bytes) -> dict[str, list[list[int]]]:
    """The three layers with our lettering (graphics/title.txt) on the original ribbon, emblem and 2."""
    new = load_pictures(SOURCES / "title.txt")
    width, height = LOGO_SIZE
    everywhere = [(x, y) for y in range(height) for x in range(width)]

    old = read_sprites(raw, LOGO_LETTERS, LOGO_SIZE)
    kept = {(x, y) for x, y in everywhere if old[y][x] and (  # the 2 and its (R)
        x >= 167 or x == 166 and not 54 <= y < 76 or x >= 161 and y >= 79 or x == 160 and 81 <= y <= 85)}
    letters = blank(width, height)
    for x, y in everywhere:
        letters[y][x] = old[y][x] if (x, y) in kept else int(new["letters"][y][x], 16)

    old = read_sprites(raw, LOGO_EMBLEM, LOGO_SIZE)
    solid = component({(x, y) for x, y in everywhere if old[y][x] not in (0, HALO)}, (88, 12))
    outside = component({(x, y) for y in range(-1, height + 1) for x in range(-1, width + 1)} - solid, (-1, -1))
    flower = spread({point for point in everywhere if point not in outside}, 2)
    halo = {(x, y) for x, y in spread(kept, 2) if y < 88}  # under the 2 the layer has no sprite below that
    halo |= {(x, y) for x, y in everywhere if new["halo"][y][x] != "."}
    emblem = blank(width, height)
    for x, y in everywhere:
        if (x, y) in flower and old[y][x]:
            emblem[y][x] = old[y][x]
        elif (x, y) in halo:
            emblem[y][x] = HALO

    ribbon = read_sprites(raw, LOGO_RIBBON, LOGO_SIZE)
    for x, y in everywhere:
        if new["ribbon"][y][x] != ".":
            ribbon[y][x] = int(new["ribbon"][y][x], 16)
    return {"ribbon": ribbon, "letters": letters, "emblem": emblem}


def copyright_picture(raw: bytes) -> list[list[int]]:
    image = read_sprites(raw, COPYRIGHT, (224, 32))
    for y, row in enumerate(load_pictures(SOURCES / "title.txt")["artists"]):
        image[y] = [int(cell, 16) for cell in row]
    return image


def title_logo(archive: Archive) -> None:
    raw = bytearray(archive.read(9))
    layers = logo_layers(bytes(raw))
    for name, pieces in (("ribbon", LOGO_RIBBON), ("letters", LOGO_LETTERS), ("emblem", LOGO_EMBLEM)):
        write_sprites(raw, pieces, layers[name])
        if read_sprites(raw, pieces, LOGO_SIZE) != layers[name]:
            raise GraphicsError(f"title {name}: something is drawn where the layer has no sprite")
    archive.replace(9, bytes(raw))
    raw = bytearray(archive.read(16))
    image = copyright_picture(bytes(raw))
    write_sprites(raw, COPYRIGHT, image)
    if read_sprites(raw, COPYRIGHT, (224, 32)) != image:
        raise GraphicsError("title copyright: something is drawn where there is no sprite")
    archive.replace(16, bytes(raw))


def place_labels(archive: Archive, rows, rom, log) -> None:
    font = Font("label")
    frames, at = {}, PLACE_FRAMES[0]
    table = bytearray()
    for number, (key, _, text) in enumerate(rows):
        if int(key) != number + 3:
            raise GraphicsError("place rows must run 3..24 in order")
        ink, size = font.draw(text)
        # Snug boxes: on the world map a sprite's empty pixels let the clouds behind it show in front of the scenery.
        total = (size + 2 + 7) & ~7
        pieces, x = [], 0
        while x < total:
            width = next(w for w in PLACE_SHAPES if w <= total - x)
            pieces.append((x, width))
            x += width
        image = blank(total, 16)
        paint(image, shift(ink, 1, 2), 15, 8, True, f"place {text}")
        for x in range(size + 2):
            image[14][x] = 8
        index = PLACE_IDS[number]
        archive.replace(index, pieces_bytes(image, pieces), same_size=False)
        if total not in frames:
            layout = struct.pack("<I", len(pieces)) + b"".join(
                struct.pack("<bbHHH", x, 0, PLACE_SHAPES[width], x // 4, 0) for x, width in pieces)
            record = struct.pack("<II", 1, 0x08000000 + at)
            if at + len(layout) + len(record) > PLACE_FRAMES[1]:
                raise GraphicsError("place frames overflow their block")
            log.put(rom, at, layout + record, f"gfx.place.frame{total}")
            frames[total] = 0x08000000 + at + len(layout)
            at += len(layout) + len(record)
        table += struct.pack("<I4b", frames[total], index, -1, -1, -1)
    log.put(rom, PLACE_TABLE + 3 * 8, bytes(table), "gfx.place.table")
    # The old extra pieces are no longer named by any label: keep them valid, but empty.
    for index in PLACE_IDS[len(rows):]:
        archive.replace(index, bytes(32), same_size=False)


def hint_labels(archives, rows) -> None:
    """A piece is a whole resource, or 'a'/'b' for the left/right 16 pixels of a 32-pixel one."""
    font = Font("hint")
    halves = {}
    for key, _, text in rows:
        archive = archives[key[0]]
        pieces = [(int(item.rstrip("ab")), item[-1] if item[-1] in "ab" else "") for item in key[1:].split("+")]
        sizes = [16 if half else len(archive.read(index)) // 4 for index, half in pieces]
        ink, size = font.draw(text)
        image = blank(sum(sizes), 8)
        if text:
            colours = (8, 12) if key[0] == "m" else (15, 4)
            paint(image, shift(ink, 1, 1), *colours, True, f"hint {text}", clip_edge=True)
            if size + 2 > sum(sizes):
                raise GraphicsError(f"hint {text}: {size + 2} px in {sum(sizes)}")
        left = 0
        for (index, half), width in zip(pieces, sizes):
            data = pieces_bytes(image, [(left, width)])
            if half:
                halves.setdefault((archive, index), {})[half] = data
            else:
                archive.replace(index, data)
            left += width
    for (archive, index), parts in halves.items():
        archive.replace(index, parts["a"] + parts["b"])


# Composite hints: layout address -> (original, English) lists of (x, shape, first tile). Shape 5 is 32x8, 4 is 16x8.
HINT_LAYOUTS = {
    # The first x puts the shorter English text on the centre of the Japanese (work it out from the drawn pixels).
    0x3A728C: ([(0, 5, 0), (20, 5, 4), (52, 5, 8)], [(12, 5, 0), (33, 5, 4)]),  # Arte Setup
    0x3A72B0: ([(0, 5, 0), (20, 5, 4)], [(7, 5, 4), (24, 5, 0)]),  # Use Arte
    0x3A72CC: ([(0, 5, 0), (24, 5, 4), (48, 5, 8)], [(10, 4, 0), (24, 5, 4), (56, 4, 2)]),  # LR: Character
    0x3A72F0: ([(0, 5, 0), (24, 5, 4), (56, 5, 8)], [(11, 5, 0), (25, 5, 8), (53, 5, 4)]),  # <>: Switch Info
    0x3A7314: ([(0, 5, 0), (24, 5, 4), (56, 4, 8)], [(16, 4, 0), (30, 5, 4)]),  # LR: Info
    0x3A73A8: ([(0, 5, 0), (24, 5, 4)], [(12, 4, 0), (26, 5, 4)]),  # LR: Flip
    0x3A73C4: ([(0, 5, 0), (24, 5, 4), (56, 5, 8)], [(11, 4, 0), (25, 5, 8), (53, 5, 4)]),  # LR: Switch Info
    0x3A73E8: ([(0, 5, 0), (32, 4, 4)], [(6, 5, 0), (38, 4, 4)]),  # Linking...
    0x3A7404: ([(0, 5, 0), (32, 5, 4), (64, 5, 8), (96, 0, 12)],
               [(8, 5, 0), (40, 5, 4), (72, 5, 8), (104, 0, 12)]),  # SELECT: Auto ON/OFF
}


def hint_layouts(rom, log) -> None:
    """English word order: where each composite hint draws the pieces it already loads."""
    for offset, versions in HINT_LAYOUTS.items():
        old, new = (struct.pack("<I", len(items)) + b"".join(
            struct.pack("<bbHHH", x, 0, shape, first, 0) for x, shape, first in items) for items in versions)
        if log.original[offset:offset + len(old)] != old:
            raise GraphicsError(f"hint layout 0x{offset:X} is not the one expected")
        log.put(rom, offset, new, f"gfx.hint.{offset:X}")


def answer_labels(archive: Archive, rows) -> None:
    font = Font("menu")
    for key, _, text in rows:
        ink, size = font.draw(text)
        image = blank(32, 16)
        paint(image, shift(ink, (32 - size) // 2, 4), 15, 8, True, f"answer {text}")
        archive.replace(int(key), pieces_bytes(image, [(0, 32)]))


def element_art(filename, names, size, colours):
    art = load_pictures(SOURCES / filename)
    if set(art) != set(names):
        raise GraphicsError(f"{filename}: unexpected element set")
    for name, rows in art.items():
        if [len(row) for row in rows] != [size] * size or set("".join(rows)) - set(colours):
            raise GraphicsError(f"{filename}: invalid {size}x{size} artwork for {name}")
    return art


def medal_labels(archive: Archive, rows) -> None:
    icons = element_art("icons.txt", (*SMALL_SIGNS, "ice"), 16, ".+#")
    for key, _, name in rows:
        index = int(key)
        palette = dict(zip(".+#", MEDAL_COLOURS[index]))
        art = icons[name]
        raw = archive.read(index)
        image = blank(32, 32)
        for tile in range(16):
            for i, value in enumerate(tile_pixels(raw, tile)):
                image[tile // 4 * 8 + i // 8][tile % 4 * 8 + i % 8] = value
        # All shades are opaque. Keep the transparent pixels and one-pixel rim.
        for y in range(1, 23):
            for x in range(1, 23):
                if all((image[y][x], image[y-1][x], image[y+1][x], image[y][x-1], image[y][x+1])):
                    symbol = art[y-4][x-4] if 4 <= x < 20 and 4 <= y < 20 else art[0][0]
                    image[y][x] = palette[symbol]
        archive.replace(index, pieces_bytes(image, [(0, 32)]))


def balloon(archive: Archive) -> None:
    """The PLAYER balloon on the Order screen (resources 46 and 47, 40x16): ink 15, edge 12, box 14."""
    ink, size = Font("hint").draw("Player")
    box = blank(38, 10, 14)
    paint(box, shift(ink, (38 - size) // 2, 1), 15, 12, True, "balloon")
    left, right = bytearray(archive.read(46)), bytearray(archive.read(47))
    for y in range(1, 11):
        for x in range(1, 39):
            data, column = (left, x) if x < 32 else (right, x - 32)
            offset = (y // 8 * (4 if x < 32 else 1) + column // 8) * 32 + y % 8 * 4 + column % 8 // 2
            keep = 0x0F if column % 2 else 0xF0
            data[offset] = data[offset] & keep | box[y - 1][x - 1] << (4 if column % 2 else 0)
    archive.replace(46, bytes(left))
    archive.replace(47, bytes(right))


def screen_labels(archive: Archive, rows) -> None:
    """Menu headings and buttons. Labels are drawn in screen space, then written back through the tilemaps; a tile that
    would need two different pictures is split onto a spare tile."""
    font = Font("menu")
    atlas = bytearray(b"".join(archive.read(index) for index in ATLASES))
    maps = {index: list(struct.unpack("<640H", archive.read(index))) for index in SCREENS}
    screen, left, top = TEXTURE_AT
    texture = tile_pixels(atlas, maps[screen][top // 8 * 32 + left // 8] & 0x3FF)
    wanted = {}  # (screen, cell) -> pixels as displayed
    for key, _, text in rows:
        number, box = key.split(":")
        box, _, nudge = box.partition(">")
        right, down = (int(value) for value in nudge.split(",")) if nudge else (0, 0)
        number, start = int(number), box.endswith("l")
        x0, y0, width, height = (int(value) for value in box.rstrip("l").split(","))
        ink, size = font.draw(text)
        image = blank(width, height, -1)
        at = 2 if start else (width - size) // 2
        paint(image, shift(ink, at + right, (height - 10) // 2 + 1 + down), 13, 14, True, f"screen {key} {text}")
        for y in range(height):
            for x in range(width):
                sx, sy = x0 + x, y0 + y
                cell = sy // 8 * 32 + sx // 8
                entry = maps[number][cell]
                if (number, cell) not in wanted:
                    if entry & 0xC00:
                        raise GraphicsError(f"screen {key}: flipped tile under the label")
                    wanted[number, cell] = list(tile_pixels(atlas, entry & 0x3FF))
                value = image[y][x]
                if value == 13 and y + 1 < height and image[y + 1][x] == 14:
                    value = 1  # shaded foot, as on the original lettering
                wanted[number, cell][sy % 8 * 8 + sx % 8] = texture[sy % 8 * 8 + sx % 8] if value < 0 else value
    uses = {}
    for number, cells in maps.items():
        for cell, entry in enumerate(cells):
            uses.setdefault(entry & 0x3FF, []).append((number, cell))
    touched = {maps[number][cell] & 0x3FF for number, cell in wanted}
    known, free = {}, []
    for tile in uses:
        if tile < 640 and tile not in touched:
            known.setdefault(tuple(tile_pixels(atlas, tile)), tile)
    jobs = {}
    for tile in sorted(touched):
        for number, cell in uses[tile]:
            pixels = wanted.get((number, cell)) or tile_pixels(atlas, tile)
            jobs.setdefault(tuple(pixels), []).append((number, cell))
    pending = []
    taken = set()
    for pixels, places in jobs.items():
        home = next((maps[n][c] & 0x3FF for n, c in places if maps[n][c] & 0x3FF not in taken), None)
        if pixels in known:
            continue
        if home is None:
            pending.append(pixels)
        else:
            known[pixels] = home
            taken.add(home)
    free = [tile for tile in sorted(touched) if tile not in taken] + list(SPARE_TILES)
    for pixels in pending:
        if not free:
            raise GraphicsError("menu atlas is full")
        known[pixels] = free.pop(0)
    for pixels, places in jobs.items():
        tile = known[pixels]
        atlas[tile * 32:tile * 32 + 32] = pack_tile(pixels)
        for number, cell in places:
            maps[number][cell] = maps[number][cell] & 0xFC00 | tile
    for position, index in enumerate(ATLASES):
        block = bytes(atlas[position * 4096:position * 4096 + 4096])
        if block != archive.read(index):
            archive.replace(index, block)
    for index, cells in maps.items():
        block = struct.pack("<640H", *cells)
        if block != archive.read(index):
            archive.replace(index, block)


def battle_labels(rows, source, rom, log) -> None:
    """Command names: one 8x8 sprite per tile, at most eight sprites a row including the discs behind them."""
    font = Font("tiny")
    tiles, layouts = [], []
    for key, _, text in rows:
        ink, size = font.draw(text)
        count = (size + 7) // 8
        image = blank(count * 8, 8)
        for x, y in shift(ink, 0, 0):
            image[y][x] = 15
        sprites = []
        for left in range(0, count * 8, 8):
            data = tile_bytes(image, left, 0)
            if data not in tiles:
                tiles.append(data)
            sprites.append((BATTLE_FIRST + tiles.index(data), left))
        row = b"".join(struct.pack("<4b", sprite, left, 0, 0) for sprite, left in sprites)
        # Discs (sprite 5) are 12 pixels wide; as in the original, they stick out by two on each side of the word.
        span = (size - 8) / (count - 1)
        row += b"".join(struct.pack("<4b", 5, round(n * span) - 2, -1, 0) for n in range(count))
        layouts.append((int(key), row.ljust(32, b"\0")))
    if len(tiles) > 12:
        raise GraphicsError(f"battle commands need {len(tiles)} tiles, 12 exist")
    for number, data in enumerate(tiles):
        log.put(rom, BATTLE_TILES + (BATTLE_FIRST + number + 38) * 32, data, f"gfx.battle.tile{number}")
    for key, row in layouts:
        log.put(rom, BATTLE_ROWS + key * 32, row, f"gfx.battle.row{key}")


def lens_font(source, rom, log):
    # BG2 has its own 8bpp tiles. Leave a blank row and column between signs.
    glyphs = element_art("lens.txt", SMALL_SIGNS, 7, LENS_COLOURS)
    start, end = 0x71FDD0, 0x721CF2
    atlas = bytearray(decompress(source[start:end]))
    if len(atlas) != 240 * 64:
        raise GraphicsError("Unexpected battle font size")
    for tile, name in enumerate(SMALL_SIGNS, 0xBB):
        atlas[tile * 64:(tile + 1) * 64] = bytes(
            LENS_COLOURS[cell] for row in (*glyphs[name], ".......") for cell in row + ".")
    stream = compress(bytes(atlas), RL)
    if len(stream) > end - start or decompress(stream) != atlas:
        raise GraphicsError("Battle font does not fit or round-trip")
    log.put(rom, start, stream, "gfx.font.lens")

    # The window has 13 inner columns. Put each label one line above
    # its icons so even an eight-element mask fits in columns 6-13.
    for addr, old, new in ((0x25F56, 3, 2), (0x25F76, 5, 4), (0x25F98, 7, 6),
                           (0x25F68, 7, 6), (0x25F8A, 5, 6), (0x25FAA, 5, 6)):
        if source[addr] != old:
            raise GraphicsError(f"Unexpected Lens coordinate at {addr:X}")
        log.put(rom, addr, bytes([new]), f"gfx.lens.coord.{addr:X}")


def small_font(source, rom, log) -> None:
    """Bold lowercase and element signs for the 8x8 menu font; every other glyph is left as it was."""
    start, end = SMALL_FONT
    font = bytearray(decompress(source[start:end]))
    glyphs = load_pictures(SOURCES / "fonts" / "small.txt")
    tiles = {chr(code): code - 0x10 for code in range(ord("a"), ord("z") + 1)}
    tiles.update({name: 0xF8 + n for n, name in enumerate(SMALL_SIGNS)})
    if set(glyphs) != set(tiles):
        raise GraphicsError(f"small.txt glyphs differ from the expected set: {sorted(set(glyphs) ^ set(tiles))}")
    for name, rows in glyphs.items():
        if [len(row) for row in rows] != [8] * 8:
            raise GraphicsError(f"small.txt: glyph {name!r} is not 8x8")
        font[tiles[name] * 32:tiles[name] * 32 + 32] = pack_tile([15 if cell == "#" else 0 for row in rows for cell in row])
    stream = compress(bytes(font), LZ77)
    if len(stream) > end - start or decompress(stream) != font:
        raise GraphicsError(f"small font: {len(stream)} bytes, room for {end - start}")
    log.put(rom, start, stream, "gfx.font.small")


def apply(rom: bytearray, log) -> None:
    source = bytes(log.original)
    labels = load_labels()
    rows = {}
    for kind, key, jp, en in labels:
        rows.setdefault(kind, []).append((key, jp, en))
    unknown = set(rows) - {"title", "place", "hint", "answer", "medal", "screen", "battle"}
    if unknown:
        raise GraphicsError(f"unknown label kinds {sorted(unknown)}")
    title, places, menu = (Archive(source, base) for base in (TITLE, MAP, MENU))
    title_labels(title, rows["title"])
    title_logo(title)
    place_labels(places, rows["place"], rom, log)
    hint_labels({"m": places, "u": menu}, rows["hint"])
    hint_layouts(rom, log)
    answer_labels(menu, rows["answer"])
    medal_labels(menu, rows["medal"])
    balloon(menu)
    screen_labels(menu, rows["screen"])
    for archive in (title, places, menu):
        archive.write(rom, log)
    battle_labels(rows["battle"], source, rom, log)
    small_font(source, rom, log)
    lens_font(source, rom, log)
