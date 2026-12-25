# Text engine, tables and controls (Phase 1B)

Status: updated 2026-12-14. Most addresses and semantics below come from the public Korean ND2
reverse-engineering repo (tools/comments/tests) and were read against the clean `AN9J` dump; entries
marked **verified** were checked locally by disassembly/bytes. Before build code depends on any
item marked **reported**, confirm it with our own disassembly or a runtime probe. Items marked
**unknown** are not guessed.

## 1. Text table map

All core tables use 4-byte absolute GBA pointers (`0x08xxxxxx`) in the clean ROM.

| Table | Offset | Stride | Count | Fields / accessor | Status |
|---|---|---|---|---|---|
| ITEM | `0x2B2CAC` | `0x14` | 157 (ID 0 placeholder; IDs 1-156 real) | `+0x00` compact name ptr, `+0x10` full description ptr, stats in between | reported; stride/name slots verified locally |
| JOB | `0x2B580C` | `0x40` | 201 | `+0x00` full-name ptr, `+0x04` compact-name ptr; `+0x14` skill IDs; rest job stats | reported |
| MONSTER | `0x2BF4D4` | `0x34` | 165 | `+0x00` compact name ptr; index 164 = `???` | reported |
| ARTE (skills/artes) | `0x374A38` | `0x14` | 232 | `+0x00` compact name, `+0x04` full name, `+0x08` third text ptr (likely description), `+0x0C/+0x10` data. Accessor `0x08008C54(index, selector)` returns `table[index*20 + selector*4]` (`0`=compact, `1`=full) | reported |
| BATTLE_NAME | `0x375D40` | `0x04` | 58 | Accessor `0x080092CC`; special branches for index -1/58/59 | reported |
| CHARACTER_BOOK | `0x2C5334` | `0x28` | 22 | `+0x00` compact name ptr (record starts with several pointers: `+0/+4/+8/+C`); accessor `0x08018D9C` | reported |
| BATTLE_COMMAND | `0x2C7B60` | `0x08` | 13 + null | `{u32 text_ptr, u32 handler_ptr}`; `0x0801C2CC` copies 0x70 bytes to stack, calls menu `0x08004D98` via `0x0801C354` | reported |
| SELECT_JOB | `0x3AE0E0` | `0x04` | 201 + null | menu call `0x0801C3B4 -> 0x08004D98`; consumer also calls strlen `0x08004DBA -> 0x080A6BDC` | reported |
| SELECT_MONSTER | `0x3AE408` | `0x04` | 164 + null | pointer list | reported |
| SELECT_PARTY | `0x3AE0C0` | `0x04` | 7 + null | call `0x0801C384 -> 0x08004D98`; normal-play entry unresolved | reported |
| SELECT_ENEMY | `0x3AE69C` | `0x04` | 7 + null | pointer list | reported |
| Hidden battle/debug lists | `0x3AE8E0` (4), `0x3AE92C` (3), `0x3AE93C` (5) | `0x04` | 4/3/5 | extra pointer lists, native 8px path only | reported |
| Default names | slots `0x9780`, `0x9788` (compact), `0x9784`, `0x978C` (full, copied 7 bytes incl. NUL) | - | 2 names | initializers at `0x9720`/`0x9734` copy into profile offsets 0/60 (19 B compact) and 19/79 (13 B full); see `work/re/coverage_diff.tsv` targets `0x2BF4A4`/`0x2BF4B0` | reported / targets verified |
| Keyboard/UI fixed labels | 9 rows at `0x3A7A70/74/78/88/8C/90/A0/A4/A8` + `0xED40`, `0xEFB4`; text origins `0x2C77BC`, `0x2C77E4`, `0x2C7810`, `0x2C7868`, `0x2C788C`, `0x2C78B8`, `0x2C791C`, `0x2C7938`, `0x2C7954`, `0x2C3890`; display routine `0x08019EF4`. Keyboard input lookup arrays `0x083A7A5C/60`, code `0x08019FC8/1A068/1A118` stay untouched | - | - | - | reported |

### Text categories

- **`full_text`** (8,945 audit bindings, 8,037 unique dialogue bodies): variable-length prose/UI drawn
  by the large-window engine with 12 px advance, wrapping/paging, `@`/`%` controls, item
  descriptions, dialogue, full names and UI templates.
- **`compact`** (1,227 audit bindings, 1,051 target starts): short fixed-field names/labels drawn by
  the compact 8 px engine; used by table names (item/job/monster/arte/select/battle/character
  book), plus some dialogue/menu strings stored in the one-byte kana encoding.
- **`keyboard_glyph_row`** / **`fixed_name`**: separate keyboard/name sources (see default names and
  name entry below).
- Audit counts summary: 10,172 original bindings = 8,945 full + 1,227 compact; the Korean v1.1
  corpus adds 197 UI bindings + 2 fixed default names (10,371 total) because of extra UI strings
  and fixed fields our pointer scan also finds as extras. Our inventory is 9,715 targets / 10,741
  slots; see `docs/re/text.md`.

## 2. Renderers and consumers (addresses are ROM offsets / Thumb entries)

| Entry | Role / ABI | Status |
|---|---|---|
| `0x080015B8` | Full-window/large text renderer. r0 = C string; window context at `0x03000040` bytes (x,y,width,height,...); 12 px advance per full glyph | reported |
| `0x0800152D` | Wrap helper called by full-name path before glyph conversion | reported |
| `0x08001674` / `0x08005078` | Glyph conversion hook sites for full names (`r4` cursor, `r6` secondary; return `0x0800167D`/`0x08001681`) and full text (`r0` source, `r6` cursor; original convert `0x080050AD`, return `0x08005081`) | reported |
| `0x080014E0` | Large-glyph pointer lookup: `font + index*32` | reported |
| `0x08001AC8` | Small/compact renderer with 12-byte window descriptor: r0=descriptor, r1=C string; descriptor `+0 x, +1 y, +2 width, +3 height, +4 cursorX, +5 cursorY, +6 mode/flags, +7 palette (0 or 11)` | reported |
| `0x08001DF0` | Simple compact renderer: r0=x, r1=y, r2=C string, r3 unused | reported |
| `0x08001DBC` | Format-then-draw wrapper: format `0x08002648` into shared buffer `0x03001460`, then small printer | reported |
| `0x08001DDC` | Variadic formatter thunk used by six exact call sites: ITEM `0x080117A5`; JOB `0x0800FED5`, `0x0800F4C9`; MONSTER `0x08019155`, `0x0800F54B`; ARTE `0x080140F5` | reported |
| `0x08002648` | **Core string formatter**: r0=output buffer, r1=template C string, r2=argument array pointer, r3=context. Supports `%s` (arg = string pointer, inserted as bytes), numeric `%Nd` (arg = int, decimal right-justified with ASCII space padding), `%l` -> byte `0x10`, `%k` -> byte `0x11`; returns normally | reported |
| `0x08002264` | Fast/fused full-label compositor used by half-space/NPC nameplate paths | reported |
| `0x080023B8` | Prompt/wait routine called after compact byte `0x11` (x-1,y-1,palette) | reported |
| `0x08001858` | Field/screen clear called on compact byte `0x10` | reported |
| `0x080025D00` (code `0x080025D08`) | Popup name copy/center: r0=object (text field at `[r0+4]`, 32-byte field), r1=source name; pads with full-width space (`0x8140`), max ~15 glyphs; callers `0x080025AC8`, `0x080025C00` | reported |
| `0x0801A25C` | Name editor import: clears 24 bytes, writes six 4-byte cells, count byte at `+25`, calls redraw `0x08019F49`; handles `0x12`, `0xDE/0xDF`, private tokens | reported |
| `0x0801A1F0` / `0x0801A1B0` | Name commit: six editor cells -> compact bytes (first 19-byte area, incl. NUL) and full name at `+19` (13 bytes) | reported |
| `0x0801A18C` | Default-vs-custom name comparison via `strcmp 0x080A6B35`; must account for encoded default names | reported |
| `0x08098960` / `0x08098971` / `0x08098980` | Event dialogue wrapper: decode input, expand variables, allocate output | reported |
| `0x0809A43C` | Direct dialogue route; wrapper must keep decoded output alive until renderer returns | reported |
| `0x08008C54` | ARTE accessor `(index, selector)` -> name ptr | reported |
| `0x08018D9C` | Character-book accessor -> name ptr, passes formatter `0x08001DDC` when unlocked | reported |
| `0x080092CC` | Battle-name accessor (index*4, special -1/58/59) | reported |
| `0x08004D98` | Generic menu-list routine (NUL-terminated pointer list); calls string length `0x080A6BDC` | reported |
| `0x0800A56E8` (literal) / `0x7F9608` table | Ending staff credits: 191 JP row pointers + zero; scroll count instruction `0xA5316` (`movs r1,#53`); staff renderer uses 8x8 ASCII tile indices `ord(ch)-0x10`, palette bank 12 | reported (from graphics research) |
| `0x080A6BDC` | Native strlen; also called directly by ARTE description path `0x08013DE4/0x08013DEA` -> `0x080A6BDC` | reported |
| `0x080A6B90/91`, `0x080A6B35`, `0x080A6AED` | Native strcpy / strcmp / strcat used by wrappers | reported |

**Why this matters:** a renderer-only hook is not enough. The Korean project found separate
consumers for length (`0x080A6BDC`), profile persistence copy (`0x080076AA`/`0x080076BC`),
honorific `strcat` (`0x080092A4`/`0x080092BC`), popup name conversion, battle notification names,
default-name comparison (`0x0801A18C`), direct dialogue and event expansion. Any encoding or
compact-token change must account for all of these. For our clean English build we should first
prefer plain bytes the existing native consumers already handle (ASCII in full text goes through the
native ASCII table; normal full-width glyphs stay two-byte CP932), and only introduce custom hook
tokens where unavoidable, with every consumer audited.

## 3. Control codes and mode switches

### `@` directives (event/dialogue preprocessor; syntax `@` + exactly one ASCII letter, **no numeric argument**)

| Token | Role | Meaning |
|---|---|---|
| `@P`, `@L` | clear/page boundary | page/screen clearing/control; both split pages; exact difference unknown; common at page starts/ends |
| `@K` | line boundary | line control; exact effect unknown (likely line clear/line control) |
| `@S` | neutral | zero-width/boundary-transparent |
| `@B`, `@G` | visible substitution | verified from event wrapper design: `@B` -> first full-name string, `@G` -> second full-name string. Full names must stay <13 bytes incl. NUL in that path |
| `@C @D @E @F @I @N @R @T`, lowercase the same | visible substitution | filled in by the letter table at `0x9A524` (starts at `B`). Capitals read the current request, lowercase the one it follows from. With no such request the code stays on screen as typed, which normal play should never reach. A townsperson not met yet is called `???` |
| `@o` | unknown | not in visible set; appears rarely; treat carefully |
| other `@x` | unknown | do not invent arguments; `@` consumes one letter only, following digits are literal text |

Request record read by the filler `0x9A43C(text, record, name mode, flag)`: giver +0 (through `0x7F2164` to the person table), place pointer
+8 (dungeon byte, room byte), monster type +0xD, monster +0xF, person +0x10, item +0x13, count +0x14. **Monster type 7 (rooms of the
Bandits' Hideout) shows the word at `0x7F21AC` instead of the monster's name.** It stands where a name stands ("They say @E is in @D"), so it is
the singular "Bandit". In a request template, person `0x3A` is the giver of the request before it: `@T` in `350658` is always Elaine.

### `%` format directives (formatter `0x08002648` and compact mode)

| Token | Meaning |
|---|---|
| `%s` | one 32-bit pointer argument -> insert that string's bytes; in known UI templates usually first directive (after optional `%l`) |
| `%d`, `%1d`..`%7d`, `%g`/`%5g`..`%7g` | one 32-bit integer argument -> decimal right-justified to N with ASCII spaces (`%g` only seen in native numeric ROM templates at `0x2C49A4`, `0x2C4C64`, `0x2C3E40`; treated as integer width) |
| `%l` | emits compact byte `0x10` (field clear / layout boundary) |
| `%k` | emits compact byte `0x11` (prompt/wait / page boundary) |
| `%h` | compact kana mode toggle; emits no glyph |
| `%t` / `%0t` | seen at start of some UI templates; neutral per spacing audit; exact runtime effect unknown |
| `0x12` (raw byte) | stored mode-toggle between two one-byte kana tables; not an ASCII control; persists across tokens |
| `0x0A` | newline; line break/boundary |
| `%` + any other character | the original drops both; the build prints them, so "20% HP" stays whole (table at `0x26B0`, `tools/events.py`) |

Raw byte scanning for `@`/`%` is unsafe: CP932 trail bytes can equal ASCII `@` (0x40) or `%` (0x25).
Scan by decoded glyph/token boundaries, never with a naive regex over raw bytes.

## 4. Fonts, glyphs and limits

- **Large full-width font**: `0x0AC3F4..0x0CA3F4`, 3,840 glyphs x 32 bytes = 122,880 B, 16x16 1bpp,
  each row little-endian u16 (bit x = pixel x). Glyph index: lead `0x81..0x87` ->
  `(lead-0x81)*192 + trail-0x40`; lead `0x88..0xFF` -> `(lead-0x85)*192 + trail-0x40`. Valid trail
  bytes in this game's mapping include `0x7F` and `0xFD..0xFF`; Python `cp932` strict validation is
  not the right parser for full text. Glyph indices 671..3020 are Hangul in the Korean build; the
  JP font cells there hold Japanese glyphs (our English work reuses/extracts only as needed).
- **ASCII -> glyph code table**: `0x0CADA4` (bytes `0x20..0x7E` -> 16-bit game codes, byte-swapped
  halfwords). Kana tables: `0x0CAE64`/`0x0CAEE0` (mode 0 + marks), `0x0CAF18`/`0x0CAF94` (mode 1
  + marks); `0xB3 + 0xDE` special -> `KANA_MODE0_TABLE[0x19]`. Verified in our codec.
- **Full-text encoding policy** seen in the Korean work: Hangul -> 2-byte game codes; `\n` -> `0x0A`;
  space -> `0x8140` full-width; printable ASCII `0x21..0x7E` stored as one byte and converted through
  `0x0CADA4` at draw time; other CP932 2-byte chars only with lead `0x81..0x87`; no `@`/`%`/`0x12`
  in plain description edits unless allowed.
- **Small 8x8 UI font**: LZ77 stream at `0x0CA3F4`, original compressed length 1,769 bytes (some
  notes say 1,997; verify consumed length with our codec), decompresses to 8,192 bytes = 256 tiles x
  32 B 4bpp. Recompression window to `0x0CABC4`; loader pointers at `0x2158` and `0x21D4` both
  point to `0x080CA3F4`. Used by compact/Simple/menu/battle HUD and ending staff roll.
- **Compact byte -> tile mapping**: `0x20..0x7E` ASCII -> tile `byte - 0x10` (space `0x20` -> tile
  `0x10`; digits `0x30..0x39` -> tiles `0x20..0x29`; uppercase `A..Z` -> tiles `0x31..0x4A`);
  `0xA1..0xDF` kana -> tile `byte-0x30` in mode 0 / `byte+0x10` in mode 1; `0xDE/0xDF` marks attach
  to previous kana; `0x12` toggles; `0x0A` newline. **Lowercase ASCII `0x61..0x7A` maps to tiles
  `0x51..0x6A`, which do hold Latin lowercase** (corrected 2026-12-22; now redrawn bold). Older note: lowercase needs font
  work. Uppercase/digits exist in the legacy compact mapping.
- **3-byte private glyph token** (Korean expansion, not in clean JP): `0x7F b1 b2`, index
  `(b1-1)*31 + (b2-1)` (b1,b2 1..31); used for their extra glyph registry. We can choose our own
  simpler clean scheme, but any custom token must be handled by every consumer (see pitfalls).
- **VRAM/tile cache constraints** (Korean final build): font base `[0x03000050]`, tilemap base
  `[0x0300004C]`, tile base index `[0x03000054]`, palette/mode byte `0x0300145A` (0 or 11), dirty
  flag `0x03001459`, window geometry `0x03000040`, formatter shared buffer `0x03001460`. Their
  compact tile cache is 72 slots non-battle / 64 battle; a 16-row hidden debug list needs 67 composed
  tiles, so hidden lists stayed on native 8 px. Battle banner upload hook `0x1F28`/`0x1F2C` copies
  0x0F00/0x0800 bytes and must preserve cached tile regions.
- **Ending staff credits**: uses shared small-font ASCII tiles `ord(ch)-0x10` with palette bank 12;
  Korean localization had to hook ending page init (`0x080A59CC`) to reload the original JP font
  from `0x0CA3F4` via `0x080033AD` because they had replaced the small font. We keep the original
  credits, so our font work must leave staff-roll tiles intact or swap the JP font back for ending.

## 5. Name entry, default names, profiles

- Editor has six 4-byte cells + count byte at `+25`; commit produces compact name <=19 bytes incl.
  NUL and full name <=13 bytes at profile offsets 0/60 and 19/79. Default names: compact slots
  `0x9780`/`0x9788`, full slots `0x9784`/`0x978C` (7 bytes copied incl. NUL); initializers
  `0x9720`/`0x9734`; compare `0x0801A18C`. Input grid uses font tiles; no pre-rendered keyboard
  bitmap. We will need a Latin keyboard mapping and to test default/edited names through dialogue,
  menus, popup, battle, save and reload.

## 6. Buffer / layout facts and pitfalls

- Historical page/wrap budget: full-width dialogue wraps at 18 full-width cells per line; event
  wrapper used a 160-byte buffer, logical 36 kinsoku / 72 page boundary, max length 158. These are
  JP-engine baselines, not our English budgets — measure our own in Phase 5.
- Korean decode capacities: full text 283 bytes incl. NUL; compact 288 bytes; event input <=283;
  formatter scratch template64/argument64/output160; dialogue stack 288.
- Slot ownership is first-NUL-inclusive; no guessed padding. Interior aliases (pointer into another
  string's body) get zero independent capacity unless proven; shared starts need per-use context.
- Seven shared/alias groups in ARTE/JOB: e.g. ARTE 158/159 share compact start `0x2BCFE0` while full
  names differ (`0x2BCFD8` vs `0x2BCFD0`). Accessor `0x08008C54` returns opaque tags; our extractor
  must keep per-slot context and not collapse variants blindly.
- Fixed fields/buffers: popup text field 32 bytes (max 15 glyphs), name editor 6x4 + count, compact
  name 19 B, full name 13 B, default compact slots 4 B / full 7 B, actor name field 10 B at actor
  `+0x13C` (Korean custom descriptor `0x444e007f`), formatter shared buffer `0x03001460`. Never
  write temporary decoded pointers into persistent structures.
- Save hazards: do not relocate save signature `0xA1E4 -> 0x2BF4C8` (`NARIKIRI`); do not touch PCM
  pointer-shaped data `0x188C38`; don't change EEPROM code; saved names must remain decodable by
  whichever scheme we ship (prefer plain native bytes, no custom private registry).
- ARMv4T/Thumb-1 only for any hand-written patch: no `blx`, `it`, `cbz/cbnz`, `movw/movt`, `nop`
  (use `mov r8,r8` as 2-byte skip), beware Thumb BL range/veneers; LZ77 to VRAM must avoid
  distance-1 references and word-pad the stream.
- Save/QA specifics are in `docs/re/save.md`; graphics/credits specifics in `docs/re/graphics.md`.

## 7. Design implications for our clean English engine (to settle in Phase 5)

1. **Full text/dialogue**: English ASCII stored as single bytes would be converted through the JP
   ASCII table to full-width glyphs at 12 px advance. We need either a VWF hook on the full renderer
   (with glyphs extracted from the ROM font or an original Latin pixel font) or a fixed-width path
   with tight budgets; VWF is strongly preferred for box width and readability. Controls `@P/@L/%k/
   %l/%h/%0t` must be preserved by any preprocessor/renderer.
2. **Compact lists/menus**: legacy compact tiles already cover digits and uppercase A-Z via
   `byte-0x10`; lowercase is available there and redrawn bold (2026-12-22), so (a)-(b) are optional. Either (a) use uppercase-only short
   labels where the game's own UI does, redesigning the small font Latin tiles for lowercase with a
   banked/private glyph mechanism, or (b) keep compact tables uppercase/abbreviation-free by widening
   the renderer via the same consumer hooks. Measure each menu box in Phase 5.
3. **Every consumer**: build a checklist from Section 2 (renderers, formatter, strlen, menu, popup,
   name editor/commit, profile copy, default compare, event expansion, actor name, arte
   description, staff roll) and test each after any encoding/font change.
4. **Original JP strings are not strict CP932**: our parser must use game lead/trail rules for full
   text; our `game_text.py` currently decodes JP via CP932 after the compact table walk and works for
   the JP strings seen so far, but validation for any new encoding must follow glyph-index bounds
   (<3840) and game lead-byte rules, not Python's cp932 strictness.
5. **Keep the native formats where possible** (plain CP932/ASCII glyph bytes, original slots) to
   avoid introducing private-token consumers at all; add custom hooks only for the VWF draw path and
   whatever compact-font extension is proven necessary.

## 8. Variable-width renderer (built 2026-12-22)

`asm/vwf.s`, assembled by `tools/thumb.py` and placed by `tools/vwf.py`, replaces two routines through 8-byte stubs:
the full-size renderer `0x15B8` and the cursor setter `0x1710`. All full-size text goes through it (BL callers `0x16EE`,
`0x25CF6`, `0x7D4B4`). The compact 8x8 renderer is unchanged.

- **Widths:** bytes `0x21-0x7E` use the glyph sheet `graphics/fonts/text.txt` and their own width plus one pixel; a
  space is 4 pixels; digits share one width. Two-byte glyphs and kana keep the 12-pixel step, and the game's own drawing
  routine still runs when they start on a cell boundary.
- **Wrapping:** a word that does not fit moves to the next line whole; a word longer than a line is broken inside.
  A dialogue line is 216 pixels. `python -X utf8 tools/vwf.py "text"` prints the lines the game will make.
- **Padded numbers:** a space before a digit is digit-wide when it is in a run of two or more, starts the string, or
  follows a colon or a two-byte glyph. Any other space is a word gap.
- **Pen:** the game keeps its cursor in whole cells (`0x03000044/45`). `0x0300145C-5E` holds how many pixels the pen
  stands short of that cell, and for which cell and row, so a moved cursor cancels it.

Space used, with the evidence:

- ROM `0x7FC000-0x7FFFFF`: zero padding at the end. Filling `0x7FB000-0x7FFFFF` with random bytes changed none of 91
  frames over four routes (new game, shop, field menus, mine). The only aligned words that point there lie in
  compressed or bulk data. `0x7FA628-0x7FA633` holds live C library heap pointers: never treat the padding as starting there.
- RAM `0x0300145B-5F`: alignment gap before the next buffer; no literal points at it, and on the same routes only the
  boot-time clear wrote it. `0x0300004C` looked free but is read by `0x08001F06`.

Seen in the emulator: English and mixed Japanese dialogue, wrapping, scrolling, the typewriter and prompts, and the shop
quantity number and the TP cost line. On the 91-frame tour Japanese text matches the previous build except for full-width punctuation, which that
build had thickened and which is now original again. Not reached: quest totals.

## 9. English event text and names (built 2026-12-22)

`tools/script.py` lays every string out in advance; `asm/events.s` + `tools/events.py` switch off the engine logic that
assumed Japanese.

- **Print path:** the full-text printer `0x16DC` formatted into the 160-byte buffer `0x03001460`. It now formats into
  1,024 bytes of heap and frees them after drawing.
- **Event routine `0x9A43C`:** converted ASCII to full-width, broke pages by byte count, put 「」 around names and added
  honorifics. Characters now stay one byte, only `@P/@L/@K/@S` break pages, and quotes and honorifics are gone. Its page
  and name buffers grew to 255 and 64 bytes; the expanded text (`0x98980`) to 580.
- **Chats** (Private Actions, `0x31F24C` onwards) are stored from the last line to the first.
- **Default names** are set at `0x9720`: two 60-byte records, menu name at +0, dialogue name at +19.
- **Saved names:** the profile holds the names of the party, so a save made on the Japanese game keeps showing them in kana.
- **Name entry:** page tables `0x3A7A64/7C/94`, character map `0x3A7A5C/60`, page index at struct `+0x18`. The editor draws and
  types the Latin page only, and cannot change page.
- **Battle names:** `0x1DC4C` copies a monster's name into the battle record at `+0x13C` and cuts it to 9 letters (`+0x102` is the
  monster number). The status line (`0x2242E`) now takes the whole name from the monster table. Quickie's name was written there
  letter by letter in kana by `0x1DA64`; it is English now. Quickie joins when Meredy fights (check at `0x1DA30`), and the
  status line never shows the name.
- **Rescue after a defeat:** `0x80A80` prints the string `0x3059D0` five times before the rescuer's words, on the same line. It held
  a Japanese dot; `tools/events.py` makes it ". ".
- **Place names in dialogue:** `@D` is the request's dungeon, from the table `0x375E28` that only dialogue reads, so "the" is part of
  those English names (the world map has its own table, `0x3A71AC`). `@F` is the floor, from the map table `0x7F7138` that the banner
  also shows; `copy_token_name` in `asm/events.s` puts "the " in front of it, except for numbered floors and Eryante's Spring.
  So lines must not write "the" before these tokens or start a sentence with them; a test checks both.
- **Prompt arrow:** it covers the last line of the box from pixel 212. `tools/script.py` keeps text out of there.
- **Fixed boxes:** window creation is `0x178C` (r1 x, r2 y, r3 width in cells). A scan of literal strings drawn right
  after it found one box too narrow for English, the strategy heading (`0x12746`, 4 -> 5 cells). Boxes whose size or text comes from a
  register are not covered by that scan.

- **Line break `@K`:** the original skipped it when the text before it was exactly 36 characters (`0x9A73A`); it always breaks now.
- **Battle messages** (arte names, "You were defeated."): the original padded them with wide spaces to centre them. `draw_centred`
  at `0x25D0C` measures the text and centres it on pixel 120. The box is `0x25A90` (r0 text, r1 y, r2 time, r3 palette).
- **Item list:** the shirt after a Root's name comes from the string at `0x117DC`, now with a space in front.

## 10. Narrow names and lists (built 2026-12-22)

`asm/names.s` + `tools/names.py` hook the loop of the compact renderer (`0x1ADE`). The 8x8 layer shows tile numbers, so a run of
words is composed into tiles of its own with `graphics/fonts/narrow.txt`.

- Tiles `0x71-0xEF`, where the font kept its kana, are a cache: an equal tile is reused, otherwise one the tilemap no longer
  shows is overwritten. Kana (Japanese player names) are drawn through the same cache.
- A run needs a lowercase letter; digits and capitals alone keep one cell each, so numbers stay aligned. A word before two or
  more spaces takes at least a cell a letter, which keeps columns in place.
- Between `%h` and `%h` letters keep one cell each: the name-entry grid. So does a letter that is a whole string, as each letter typed into the name box is.
- The arte box prints the description, a line break, then the TP cost and elements. The original broke the line only after 35 bytes or
  fewer; `0x13DE8` now looks at whether the pen is still on the first row.

## 11. Optional patch (built 2026-12-23)

`asm/qol.s` + `tools/qol.py`, only in `narikiri2_en_qol`. Buttons: held `0x03003370`, just pressed `0x03003368`, repeating
`0x0300336C`. All of this was read from the code and **verified** in the emulator unless marked.

- **Dungeon steps:** `0x7DAA8` takes a direction and starts a step of 8 pixels. The speed is in 1/16 pixel a frame: `0x10`, or `0x20`
  while B is held (`0x7DAC4`). Town and world map moves take 16-20 frames and are unchanged.
- **Battle start:** `0x7F894` picks how a random battle begins. While B is held, a story flag (`0x47D`) is set and nobody has the arte
  Vigilance (230), the two surprise attacks are possible. Outcomes, each seen by forcing it: 0 normal, 1 enemies behind the party,
  2 an enemy beyond the party (behind it when alone), 3 enemies far away. Chances in 128: walking 96, 0, 0, 32; running 39, 38, 38, 13.
  Encounters count steps, not time (`0x02001CA0`). The patch flips both tests, so the odds stay with running, and lowers the limits at
  `0x7F8C2`, `0x7F8D4` and `0x7F8DC`: running is 83, 16, 16, 13.
- **Text:** `0x1568` waits after a letter and `0x23B8` at the end of a page; a press of A, B, L or R already ended either. Holding R now
  does too, a page staying 8 frames. Window byte +11 marks text that may not be hurried, and is respected.
- **Trade screen:** mode `0xA3F5D`. Record: +0 own number, +4 the other's, +0xA0 pointer to the outfit given, +0xA4 outfit received,
  +0xE0 partner lost. Outfits are 56 bytes from `[0x02003FF8] + 0xFC`, 40 of them: +0 number, +1 level, +2 gender. The trade copies
  one over the other, sets flag `0x374` + number (the clothing book) and saves.
- **Alone:** when the connection check fails (2 or 6), the link is switched off and the received words are filled in every frame, so
  the rest of the game's trade runs as it is. `0x85D0` makes the new outfit. The save changes in the outfit, its flag and the checksum.
- **Nothing needs trading:** following the tailor's table `0x374714` from the two starting outfits reaches all 200. Whether every item
  can be found was not checked.
- Not tested: a real cable trade with this patch.
