# Tales of the World: Narikiri Dungeon 2 - English translation

**Version 1.1-beta** is an unofficial English translation of **Tales of the World: Narikiri Dungeon 2** (Game Boy Advance, Namco, 2002).
The story, requests, menus, items, artes, monsters and title screen are in English. The original staff credits remain in Japanese.
Choose **Standard** for the original gameplay or **QoL** for faster text, running by default and outfit trades without a cable.

**Made with AI.** Claude and OpenAI Codex assisted with translation, programming, graphics and testing under human direction.
The translation has not had a full review by a Japanese-speaking human.

**[Releases](https://github.com/Ashnard/narikiri-dungeon-2-english/releases)** | [How to patch](#how-to-patch) | [Changelog](CHANGELOG.md) | [Known limits](#known-limits) | [Report a problem](https://github.com/Ashnard/narikiri-dungeon-2-english/issues)

Version 1.1-beta brings the Narikiri Dungeon 3 translation's colored Magic Lens icons and shaded Monster Book medallions to both patches.

| Japanese | English |
|:-:|:-:|
| ![Opening scene in Japanese](docs/screenshots/compare_story_jp.png) | ![Opening scene in English](docs/screenshots/compare_story_en.png) |
| ![Main menu in Japanese](docs/screenshots/compare_menu_jp.png) | ![Main menu in English](docs/screenshots/compare_menu_en.png) |

| | | |
|:-:|:-:|:-:|
| ![Title screen](docs/screenshots/title.png) | ![World map](docs/screenshots/world_map.png) | ![Town](docs/screenshots/town.png) |
| ![Church](docs/screenshots/church.png) | ![Battle](docs/screenshots/battle.png) | ![Clothing](docs/screenshots/clothing.png) |

### Element icons

| v1.0 | v1.1-beta |
|:-:|:-:|
| ![Original Magic Lens signs](docs/screenshots/lens_v1.0.png) | ![Colored Magic Lens signs](docs/screenshots/lens_v1.1-beta.png) |
| ![Original Monster Book discs](docs/screenshots/book_v1.0.png) | ![Shaded Monster Book discs](docs/screenshots/book_v1.1-beta.png) |

These Mesen captures use temporary overrides to show all eight signs at once and preview the unused Ice disc at bottom right.
Enemy attributes are unchanged.

## How to patch

You need your own clean dump of the Japanese game (`AN9J`, 8 MiB, CRC32 `231B9FCA`,
SHA-1 `2FEB4CFF9485C68758C1FAC847C6EB907E747A01`).

1. Extract `narikiri2_en_v1.1-beta.zip` and choose **one** patch. The ZIP contains no game ROM.
   - **Standard** (`narikiri2_en.bps`) preserves the original gameplay.
   - **QoL** (`narikiri2_en_qol.bps`) includes the entire translation and the [optional extras](#extras-in-the-optional-patch).
2. Apply your chosen patch directly to the clean Japanese dump with [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) or
   [Floating IPS](https://github.com/Alcaro/Flips).
3. Check the resulting 8 MiB `.gba` file against the table below, then play it in an emulator or on a flash cartridge.

**Upgrading?** Back up your in-game save first. Start again from the clean Japanese dump.
Do not stack patches. Start the new ROM from power-on and load an in-game save instead of a savestate.

| Patched game | CRC32 | SHA-1 |
|---|---|---|
| Standard | `DD2C7EB9` | `1A2442A045D222B8F6115F453693DD0C6E09F66E` |
| QoL | `340A603C` | `6489D7891B93B120DD737BD5E9C85EC9D397A19F` |

In-game saves from the Japanese version load, but names stored in them stay in Japanese. Do not load its savestates.

## Extras in the optional patch

- **Run by default** in dungeons. Hold B to walk. Running still risks surprise attacks, but in about 1 battle in 4 instead of 3 in 5.
- **Quick text** lets you hold R to show text at once and turn pages. It stops at choices.
- **Trade without a cable** lets you swap an outfit for its counterpart (such as the boy's Swordsman for the girl's) at the same level, with
  that level's basic statistics.

## Known limits

The v1.0 checks covered all 247 story scenes. In v1.1-beta we checked both icon sets in Mesen on both builds. A continuous start-to-finish playthrough,
physical hardware and link-cable trading remain unverified. If you find a problem, please include your patch variant,
emulator or hardware, steps to reproduce it and a screenshot in your report.

## Building from source

From the source repository, use Python 3.12 or newer and put the clean dump at `rom/narikiri2.gba`.

```sh
python -X utf8 tools/check.py    # run the tests
python -X utf8 tools/build.py    # write both patches to build/
```

The script is in `script/en/`, names and terms in `glossary.md`, technical notes in `docs/re/`.

## Credits

- **Translation and hacking:** [Ashnard](https://github.com/Ashnard)
- **Technical reference:** GimoXagros's Korean Narikiri Dungeon 2 project (notes only, no text, code or fonts used)
- **Fonts:** RetroSans and PixelSans by [SpicyGame Studios](https://spicygame.itch.io/fonts) (CC0)
- **Original game:** Alfa System and Namco

The tools and English text use the [MIT licence](LICENSE). The game belongs to its owners. This fan project has no connection to Bandai Namco.
Please do not share patched ROMs.
