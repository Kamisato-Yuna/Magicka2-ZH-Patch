# Magicka 2 · Simplified Chinese Localization Toolkit

[简体中文](README.md) · English

An unofficial, native-resource localization toolkit for the Windows Steam release of Magicka 2. No injected DLLs, executable changes, saves, or proprietary game files are included.

**v1.0.0:** 2,751 independently translated Simplified Chinese entries are bundled. The native patch is generated locally from a legitimate installation; no legacy third-party catalog or game files are distributed.

## Features

- Rebuild the English localization index (2,751 string IDs), preserving format tags and all other languages.
- Extend the native font atlases from a locally supplied font; retain original Latin glyphs.
- Set movie subtitles to 24 instead of 32 and enable native Simplified Chinese line breaking for dialogue.
- Verify the original game build and staged resources; back up first and restore safely.
- No account, reward, DLC, DRM or executable changes.

## Requirements and usage

Windows Steam app 238370, build 3982521, Python 3.11 or later. Close the game, keep Steam's game language set to English, and verify the stock game files.

```powershell
git clone https://github.com/Kamisato-Yuna/Magicka2-ZH-Patch.git
cd Magicka2-ZH-Patch
python -m pip install .
magicka2-zh apply --font "C:\Path\To\NotoSerifSC-VF.ttf"
```

You can also install the Python wheel from [Releases](https://github.com/Kamisato-Yuna/Magicka2-ZH-Patch/releases). The complete independent catalog is used by default; `--translation` accepts an authorized custom catalog.

Use `--game "<Steam game folder>"` before the subcommand if autodetection fails. `build` creates a staged patch without modifying game files; `install` applies it. `restore` restores the exact stock bundles. Default local state: `%LOCALAPPDATA%\Magicka2-ZH-Patch`.

Download fonts from the [official Noto CJK project](https://github.com/notofonts/noto-cjk) or supply a font you have permission to use.

For contributor workflows and catalog format, see [docs/TRANSLATING.md](docs/TRANSLATING.md).

## License

MIT applies to original tooling code and documentation only; independently authored translation contributions use [CC BY-NC 4.0](LICENSE-TRANSLATIONS.md), only to the extent the new expression is licensable. Game rights remain with their respective owners. This is an unofficial, noncommercial fan project, not endorsed by the developer or publisher. See [NOTICE.md](NOTICE.md).
