# Graphics-text survey (Phase 1E)

Status: updated 2026-12-14 from (a) verification on our clean `AN9J` dump, (b) the public Korean ND2
repo (file/line references available there; treated as third-party research, not copied text), and
(c) our own compression work in `docs/re/compression.md`. Items marked **verified** were checked in
our dump; **reported** needs local screenshot/disassembly proof before redrawing. Anything not yet
observed in our own clean-boot tour is still open.

## 1. Resource tables and loader

Three relative resource tables cover the discoverable baked-graphics assets:

| Table | Count | Entries | Contains |
|---|---|---|---|
| `0x3768F8` | 20 | 0x37694C.. | title palettes, title logo/copyright, title prompts, Namco logo |
| `0x380F08` | 135 | ... | map labels, map hints/INFO, misc map assets |
| `0x3A7ADC` | 87 | ... | menu atlases, hint strips, YES/NO, formation border, battle palettes |

Layout (**verified** on the title table): `u32 count` at table, then `count` u32 offsets relative to
the table; resource start = `table + offset`. Accessor `0x080033FC` implements this. Decompression
call `0x080033D4` dispatches type `0x10` to `0x080A6040` (SWI `0x11`, LZ77UnCompWram) and type `0x30`
to `0x080A604C` (SWI `0x14`, RLUnCompWram); other type bytes skip decompression. `0x080033AC` /
`0x080A603C` / `0x080A6048` are nearby entry points of the same loader family (reported).

The Korean repo's audit classifies the 242 entries as: 227 decompressible, 13 raw RGB555 palettes,
2 strict-RL edge cases (JP-original map resources 32 and 43 decode cleanly with zero overshoot; only
the inherited Korean build kept overlong streams). GBA Huffman (`0x20`) is not used by the game's
asset tables (reported; our stream scan saw no required Huffman stream).

## 2. Title archive `0x3768F8` (20 entries) — verified start offsets

| Index | Offset -> ROM | Type / decoded | Content | Scope |
|---|---|---|---|---|
| 0 | 0x37694C | raw 128 B palettes banks 0-3 | logo/copyright palettes | keep |
| 1,2 | 0x3769CC, 0x3769EC | raw 32 B each | palettes banks 4,5 | keep |
| 3 | 0x376A0C | RL -> 20480 B | title/font-like asset, owner TBD | keep unless text |
| 4 | 0x37B3D0 | LZ77 -> 1280 B | TBD | inspect |
| 5,6,7 | 0x37B934, 0x37B9B4, 0x37B9D4 | raw 128+32+32 B | second palette set | keep |
| 8 | 0x37B9F4 | RL -> 2688 B | TBD | inspect |
| 9 | 0x37C09C | RL -> 17088 B (534 tiles) | **title logo** (OAM 19 pieces, 4bpp) | **redrawn in English, section 9** |
| 10 | 0x37E370 | RL -> 512 B | title prompt (PRESS START region, 64x16 px) | **redraw English** |
| 11 | 0x37E4E8 | RL -> 256 B | cursor/decoration? | inspect |
| 12 | 0x37E584 | RL -> 384 B (12 tiles) | title menu TRADE/EXCHANGE, 3x16x16 pieces stored middle/right/left | **redraw English** |
| 13 | 0x37E6AC | RL -> 512 B | title menu CONTINUE | **redraw English** |
| 14 | 0x37E834 | RL -> 512 B | title menu NEW GAME | **redraw English** |
| 15 | 0x37E9D4 | RL -> 640 B | title menu RESUME/SUSPEND | **redraw English** |
| 16 | 0x37EBE8 | RL -> 3328 B (104 tiles) | copyright line (lower English row y149..159 already English) | company/year row stays; the artists' names above it redrawn |
| 17 | 0x37F3E0 | RL -> 3584 B | TBD | inspect |
| 18 | 0x37FC34 | RL -> 1440 B (45 tiles) | Namco splash sub-logo | **keep logo** |
| 19 | 0x3800B4 | RL -> 6144 B | TBD | inspect |

Title prompts are 4bpp, 32 px wide (last piece 16), 16 px tall, stored in reverse piece order (right
to left) and drawn as OAM strips (reported). Any replacement must fit inside the original JP slot (or
another proven-owned location) and preserve the next resource start.

## 3. Map archive `0x380F08` (135 entries)

- Map label records at `0x2C23B8`: 25 x 8-byte records. First u32 = pointer to frame; last 4 bytes =
  up to four signed resource IDs (0..255, -1 padded). Rows 0-2 = INFO/hint strip graphics; rows 3-24
  = **22 place labels** (reported; local table read is a quick Phase 1E check).
- Frames: `u32 count`, ptr to layout; layout: `u32 piece_count` then `<bbHHH>` per piece
  (x, y, shape 6=32x16, tile offset, flags). Label resources observed in the Korean build are indices
  9..30, scattered at `0x3824B8..` as RL streams of 64..256 decoded bytes (max 96 px wide, 32x16 per
  piece, 4bpp 8x8 row-major tile order, ink 15/edge 8, underline row y=14). **This is the Japanese
  place-name text**; all 22 labels are in scope. Original JP table already contains label resources
  for all rows; identify the exact JP row-to-resource mapping before editing.
- Hints/INFO: index 5 (`0x3822E4`, RL->128 B, 32x8 INFO), 6 (`0x38233C`, RL->128 B), 7 (`0x3823BC`,
  RL->64 B) are 4bpp; hints 6/7 are modified in the Korean build (short "L/R" etc.), so JP originals
  need translation/redraw where Japanese. Index 8 (`0x3823F0`, RL->256 B) unknown.
- No separate world-map/opening caption graphic was found by the Korean project; opening story text
  is likely in dialogue/portrait rendering. Verify in our cold-boot tour.

## 4. UI/hint archive `0x3A7ADC` (87 entries)

- **Menu atlases 0-4**: indices 0..4 at `0x3A7C3C`, `0x3A8558`, `0x3A8E4C`, `0x3A96DC`, `0x3A9FB8`
  (LZ77 -> 4096 B each = 256x32 px, 128 4bpp tiles), palette index 86 (`0x3AD8F0`, 512 B). These carry
  menu header/button labels (Korean repainted the shop title region x192..255,y0..23; other regions
  correspond to other menus). In scope where Japanese; survey exact tile regions from JP tiles.
- **Hints (17 strips)**: indices 32,33,35,36,37,38,39,41,42,43,45,59,60,70,71,73,74, at JP starts
  `0x3ABB28..0x3AD28C`, RL -> 128 B each (some 64/256), 32x8 4bpp, ink 15/edge 4. Blank suffix pieces
  34,40,72 are empty spacers. In scope.
- Index 5 (`0x3822E4`, INFO) belongs to the map table above. Index 44 (`0x3AC014`, RL->64 B, 16x8)
  has no audited consumer; index 48 (`0x3AC1D8`, RL->128 B, 16x16) is the formation leader border
  (not text). Index 82 (YES) / 84 (NO, `0x3AD774`, RL->256 B, 32x16) are prompt sprites; JP originals
  need English redraw. Palettes 85 (`0x3AD870`, 128 B) and 86 (`0x3AD8F0`, 512 B).

## 5. Raw battle graphics (uncompressed 4bpp tiles, OBJ order)

- **Status atlas** `0x6D587C..0x6D6C3C`: PAUSE at `0x6D60BC` (40x16, 320 B, ink15/edge5); TARGET at
  `0x6D63BC..0x6D645C` (40x8, 160 B). Damage digits/arrows/dashes untouched.
- **Battle result atlas** `0x6D6C3C..0x6D7B7C`: BONUS (tile 0, 48x16, `0x6D6C3C..0x6D6DBC`), GALD (tile
  12, 40x16, stored rightmost 32-px piece first, `0x6D6DBC..0x6D6EFC`), EXP (tile 22, 32x16,
  `0x6D6EFC..0x6D6FFC`), LEVEL (tile 30, 32x16, `0x6D6FFC..0x6D70FC`), LEVEL UP (tile 38, 24x16,
  `0x6D70FC..0x6D71BC`), HIT (tile 100, 32x16, `0x6D78BC..0x6D79BC`), SKILL (tile 108, 32x16,
  `0x6D79BC..0x6D7ABC`), SKILL UP (tile 116, 24x16, `0x6D7ABC..0x6D7B7C`). Numerals are tiles 44..99
  (`0x6D6C3C+44*32..+100*32`) and stay.
  - Korean notes say the JP-original TARGET/HIT/BONUS/EXP/GALD/LEVEL UP tiles were restored because
    the Japanese game's graphics were already English/acceptable there. **Verify by rendering the JP
    tiles**; if already English they need no redraw. SKILL/SKILL UP and PAUSE need checking too.
- **Battle command atlas** `0x6D7CBC..0x6D83BC` (0x700 B) with frames 6..17 reading tiles 44..55; Korean
  overwrote 8 tiles (`sprite+38`) for its four command words, layout records at `0x3AFF88 + n*32`.
  JP originals likely carry Japanese command labels; survey/translate.
- Layout/OAM/palette guards: frame pointers `0x2C8B0C..0x2C8B30`, OAM `0x3AF47C..0x3AF610`, status
  palette `0x6D83BC..0x6D83DC`.

## 6. Fonts and credits (relationship to English text)

- **Large full-width font**: `0x0AC3F4..0x0CA3F4`, 3840 glyphs x 32 B = 122,880 B, 16x16 1bpp rows.
  Used by full dialogue/large menus/compact expansion via `0x0CADA4` ASCII table.
- **Small 8x8 UI font**: LZ77 at `0x0CA3F4` -> 8192 B = 256 tiles x 32 B, 4bpp. Stream used ~1997 B;
  reserved window to `0x0CABC4`; absolute pointers `0x2158` and `0x21D4` both point at `0x080CA3F4`.
  Offsets/tile indices are used by menus, battle HUD, item/shop UI and **ending staff credits**.
- **Compact/name font**: large-font entries indexed through the `0x0CADA4` table.
- **Ending staff roll**: uses 8x8 ASCII tile indices `ord(ch)-0x10`, palette bank 12, and the original
  JP small font. Korean localization replaced the shared small font, so they had to hook ending page
  init (`0x080A59CC`) to reload the original JP font from `0xCA3F4` (1997 B -> 8192 B) via
  `0x080033AD`; credits staff table at `0x7F9608` (JP 191 pointers + zero), pointer literal `0xA56E8`,
  scroll count instruction at `0xA5316` (`movs r1,#53`). **The original staff credits stay**, so our
  English font work must either leave the tiles used by the staff roll intact or preserve/reload the
  JP font for that screen. Credits text itself stays Japanese.
- **Name entry**: no pre-rendered keyboard/grid asset found; drawn from font tiles. We will need a
  Latin keyboard mapping (Phase 5), separate from tile graphics.

## 7. Scope list (first pass)

- **In scope to redraw in English:** title prompts 10, 12, 13, 14, 15; map place labels (22 rows) and
  Japanese hint/INFO strips; menu atlas text regions that are Japanese; prompt YES/NO sprites if
  Japanese; battle command/status/result words that are Japanese in JP (check PAUSE/TARGET/SKILL/
  SKILL UP and any already-English labels; keep already-English JP tiles untouched).
- **Kept as in the original:** the staff credits roll. The Namco logo (idx 18) stays as it is.
- **Not text:** formation border idx 48, palettes, unused idx 44, numerals/digits, damage/arrow
  sprites, frames/OAM records.
- **To verify in our own cold-boot/menu tour:** title entries 3,4,8,11,17,19; index 8 of map table;
  menu atlas regions; which JP battle labels are already English; any text baked into other raw
  atlases not listed by the Korean project (their audit warns it does not cover every game asset).

## 8. Pitfalls

- Only header types `0x10` and `0x30` decompress; a `00` or `04` type byte skips/breaks the loader
  (caused formation-border and CP44 bugs in the Korean lineage). Start from clean JP bytes.
- SWI LZ77 to VRAM buffers halfwords; distance-1 references can read stale VRAM. Our compressors for
  VRAM-destined streams must avoid distance 1 (`vram_safe`) and zero-pad to a 4-byte boundary after the
  consumed stream.
- RL final blocks may legally overshoot declared size by up to 3 bytes; LZ/RL capacity checks must use
  decoded stream length, not gap to the next resource blindly.
- Never treat compressed suffix/padding as free without a pointer/xref and trap-byte proof. Never
  relocate the absolute pointer `0x131354 -> 0x083824EA` (inside PCM) or the EEPROM save signature.
- Baked pieces can be stored right-to-left (title prompts, GALD) or hidden behind overlapping OAM;
  edit raw tile order and keep untouched pieces byte-exact.
- Cold boot after any graphics/font change; savestates keep old VRAM and hide bugs.

## 9. What the redraw established (2026-12-22; corrects the sections above)

Implemented in `tools/textgfx.py`; the words are in `graphics/labels.tsv`. `tools/preview_gfx.py` renders any built ROM.

- **More tables.** The ROM has about 170 relative resource tables, not three. The battle, effect, event, portrait, ending and
  dungeon-tileset tables were viewed and show no further Japanese lettering.
- **Character and monster sprites** (2026-12-23): all 113 tables in `0x41ECF0..0x6AC5CC` (3,925 images) were drawn and
  viewed; no lettering. `0x41ECF0` and `0x5FD70C` hold raw tiles of weapons and effects. For the others, a record is image
  table, frame table, 16-colour palette. A frame is `u32 n`, then `<bbHHH>` pieces as in section 3; the size is the low
  nibble of the shape. One RL stream (`0x5FC660`) runs past its header size and has to be cut there.
- **Already English:** PRESS START, INFO, HELP!, SHOP, TRADE, PAUSE, TARGET, BONUS, GALD, EXP, LEVEL, HIT, SKILL.
- **Title logo** (resource 9) is three sprite layers with a palette each: ribbon (bank 0), letters and the 2 (bank 2), and
  behind them the emblem with the pale glow round the letters (bank 1). The emblem is whole under the letters. Sprite places are
  `LOGO_*` in `tools/textgfx.py`; there is no sprite below y 88 under the 2, nor for the copyright line's upper row right of
  screen x 200. `tools/draw_title.py` (needs Pillow) draws the lettering into `graphics/title.txt`, which the build reads;
  `--preview OUT.png` shows it. The letter shapes are our own, so no font licence applies. The game shows muted palettes.
- **Title choices** (resources 12-15) share palette bank 3 with PRESS START: 12 gold, 11 olive edge, 10 black shade. The menu
  shows one at a time and Up/Down changes it: Continue, New Game and Trade with an ordinary save, only Resume with a suspended
  game, only New Game without a save. All four were seen in the menu (2026-12-23).
- **Place labels** use map resources 9-51 (not 9-30); only the table at `0x2C23B8` reads them. Now one resource per label,
  with new frames in the old frame block `0x380AC4..0x380D34`. Keep the sprite boxes snug: on the world map, clouds behind
  a sprite show in front of the scenery wherever the sprite's box is empty.
- **Menu screens** are tilemaps 5-21 over atlases 0-4 (tiles 0-639). The redraw paints in screen space and splits tiles that
  would need two pictures. Tiles 576-639 are blank and in no map; the current text does not need them. Map entries of 640
  and above exist and are left alone. Tile 510 is the blank tile the code uses.
- **Composite hints** load several resources and place them through a layout (`HINT_LAYOUTS`). English word order needs only
  layout changes, no code changes. The right half of resource 36 holds the end of "Character".
- **Element medallions** 51-58 and 67 use the 16×16 art in `graphics/icons.txt`, centered at (4,4)
  inside 24px discs. The original palettes, rim and transparency remain. The v1.1-beta art comes from
  the Narikiri 3 translation's elements.py with a new Ice snowflake for 55. None of the 142 Monster
  Book entries displayed Ice. To preview it in Mesen, run menu_lists.lua in monsters mode with
  book_ice.lua, which temporarily substitutes entry 55 for Water (52) in emulator memory.
- **Magic Lens** uses the separate 7×7 color art in `graphics/lens.txt` for tiles BB-C2 of the
  RL sheet at 0x71FDD0. The blank right column and bottom row separate adjacent signs and labels.
  The small menu font remains monochrome. Origin, Thunder and Aqua map to elemental, lightning and water.
- **Battle commands:** 12 tiles at sprites 6-17, four rows at `0x3AFF88`; sprite 5 is the dark backing disc.
- **Small font:** lowercase Latin exists at tiles `0x51..0x6A` and was redrawn bold. Tiles `0xF8..0xFF` hold eight kanji
  element signs (no reference found; `0xFD` read as water). None of the 191 staff-roll lines uses a redrawn tile.
- **Dialogue text:** drawn by the variable-width renderer from `text.txt` (`engine.md` section 8); the 16x16 font itself is original. ASCII `,` and `.` map to `0x8143` and `0x8144` instead of the Japanese marks.

Seen in the emulator: all four title choices, all 12 town labels, 8 of 10 world-map labels, main menu and all its
submenus, both shops with Buy and Sell, trade, Yes/No, one medallion (earth) and the four battle commands.

Drawn by the game in scratch copies of the build that swap only which entry is drawn (2026-12-23): Phantom Castle and
Dragon Maze (in the place of Hunter's Woods), the other eight medallions, Use Arte and LR: Switch Info. All are clean.
Not yet reached by normal play; Use Arte needs Julio or Caro to know an arte, then Left or Right on their artes screen.

Composite hints go through `0x14E00` (hint, x, y; the x is fixed per screen), single ones through `0x14CDC`. The trade code
loads LR: Switch Info (hint 13, at `0xA4F58`) and Linking... (hint 14, at `0xA44E0`). No code that loads Page, Next and
Assign (menu entries 42, 43 and 45) was found. They are in English anyway.
