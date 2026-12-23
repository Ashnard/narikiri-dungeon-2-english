# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| `fonts/RetroSans.ttf` | SpicyGame Studios, https://spicygame.itch.io/fonts | CC0 1.0 (stated in the font's name table) | yes | menu buttons, Yes/No (`graphics/fonts/menu.txt`) | baked at 17 px |
| `fonts/PixelSans.ttf` | SpicyGame Studios, same page | CC0 1.0 (same) | yes | place names (`graphics/fonts/label.txt`), dialogue text (`graphics/fonts/text.txt`) | baked at 11 px; `M`, `W`, `m`, `w` and `%` of the dialogue sheet redrawn wider and `~` lower in `tools/bake_fonts.py` |
| `graphics/fonts/hint.txt`, `tiny.txt`, `small.txt`, `narrow.txt` | drawn for this project | MIT (repository) | yes | hint strips; battle commands; lowercase and element signs of the 8x8 font; names and lists | - |
| `graphics/title.txt` | drawn for this project by `tools/draw_title.py` | MIT (repository) | yes | title logo and artists' line | - |
| `graphics/fonts/title.txt` | drawn for this project after the game's own PRESS START | MIT (repository) | yes | title choices | - |
| the game's 16x16 dialogue font | clean ROM, read at build time | game asset, not stored here | as part of the patch | Japanese and other full-width dialogue characters | none |

Not used and not committed: `BoldPixels` (CC BY-SA), and `GrapeSoda`, `monogram.ttf` and `04B_03` (no licence stated in the file).

Dialogue uses `text.txt` with a width per letter (`docs/re/engine.md` section 8). The game's own Latin glyphs were compared and
are about a third wider (34 characters a line against about 45), so they are not used.
