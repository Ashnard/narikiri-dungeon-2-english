# Tales of the World: Narikiri Dungeon 2 - English translation

An unofficial English patch for **Tales of the World: Narikiri Dungeon 2** (Game Boy Advance, Namco, 2002). The story, requests, menus,
items, artes, monsters and title screen are all in English. Gameplay is unchanged.

**Made with AI:** the translation, code and redrawn graphics are the work of Anthropic's Claude under human direction, and nobody who
reads Japanese has reviewed them.

**[Download](../../releases)** | [How to patch](#how-to-patch) | [Known limits](#known-limits) | [Report a problem](../../issues)

| Japanese | English |
|:-:|:-:|
| ![Opening scene in Japanese](docs/screenshots/compare_story_jp.png) | ![Opening scene in English](docs/screenshots/compare_story_en.png) |
| ![Main menu in Japanese](docs/screenshots/compare_menu_jp.png) | ![Main menu in English](docs/screenshots/compare_menu_en.png) |

| | | |
|:-:|:-:|:-:|
| ![Title screen](docs/screenshots/title.png) | ![World map](docs/screenshots/world_map.png) | ![Town](docs/screenshots/town.png) |
| ![Church](docs/screenshots/church.png) | ![Battle](docs/screenshots/battle.png) | ![Clothing](docs/screenshots/clothing.png) |

## How to patch

You need your own clean dump of the Japanese game (`AN9J`, 8 MiB, CRC32 `231B9FCA`,
SHA-1 `2FEB4CFF9485C68758C1FAC847C6EB907E747A01`).

1. Get **one** patch from the [Releases page](../../releases):
   - `narikiri2_en.bps`: the translation.
   - `narikiri2_en_qol.bps`: the translation plus the extras below.
2. Apply it to the dump with [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) (in a browser) or
   [Floating IPS](https://github.com/Alcaro/Flips).
3. Play the new `.gba` file in an emulator or on a flash cartridge.

| Patched game | CRC32 | SHA-1 |
|---|---|---|
| `narikiri2_en` | `F31166B3` | `89BCFA65F565065A12B1E58A58B432E00CAF457B` |
| `narikiri2_en_qol` | `FB9402AE` | `466D83AB82490B15F56580DE37F73BB8D85E9A84` |

In-game saves from the Japanese version load, but names stored in them stay in Japanese. Do not load its savestates.

## Extras in the optional patch

- **Run by default** in dungeons; hold B to walk. Running still risks surprise attacks, but in about 1 battle in 4 instead of 3 in 5.
- **Quick text:** hold R to show text at once and turn pages. It stops at choices.
- **Trade without a cable:** swap an outfit for its counterpart (such as the boy's Swordsman for the girl's) at the same level, with
  that level's basic statistics.

## Known limits

Trading over a link cable is untested, and the game has not yet been played from start to finish in one go. Found a problem? Please
open an issue with a screenshot.

## Building from source

With Python 3.12 or newer and the clean dump at `rom/narikiri2.gba`:

```sh
python -X utf8 tools/check.py    # run the tests
python -X utf8 tools/build.py    # write both patches to build/
```

The script is in `script/en/`, names and terms in `glossary.md`, technical notes in `docs/re/`.

## Credits

- **Translation and hacking:** [Ashnard](https://github.com/Ashnard)
- **Technical reference:** GimoXagros's Korean Narikiri Dungeon 2 project (notes only; no text, code or fonts used)
- **Fonts:** RetroSans and PixelSans by [SpicyGame Studios](https://spicygame.itch.io/fonts) (CC0)
- **Original game:** Alfa System and Namco

Tools and English text: [MIT licence](LICENSE). The game belongs to its owners; this fan project has no connection to Bandai Namco.
Please do not share patched ROMs.
