"""Command-line interface for the native localization toolkit."""

import argparse
import json
import os
import re
import sys
import struct
from pathlib import Path

from . import __version__
from .patch import build, install, restore, source_strings, validate, read_translation


def default_state():
    return (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local/share")))
        / "Magicka2-ZH-Patch"
    )


def detect_game():
    roots = []
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                roots.append(Path(winreg.QueryValueEx(k, "SteamPath")[0]))
        except OSError:
            pass
        roots.append(
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
            / "Steam"
        )
    for root in list(roots):
        lib = root / "steamapps/libraryfolders.vdf"
        if lib.is_file():
            for p in re.findall(
                r'"path"\s+"([^"]+)"', lib.read_text(encoding="utf-8", errors="replace")
            ):
                roots.append(Path(p.replace("\\\\", "\\")))
    for root in roots:
        game = root / "steamapps/common/Magicka 2"
        if (game / "engine/Magicka2.exe").is_file():
            return game
    raise ValueError(
        "Cannot locate Magicka 2. Pass --game with the Steam installation directory."
    )


def choose_font(paths):
    if paths:
        return [Path(p) for p in paths]
    candidate = (
        Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts/NotoSerifSC-VF.ttf"
    )
    if candidate.is_file():
        return [candidate]
    raise ValueError(
        "Pass --font to a local Noto Serif SC (Medium) font file. See README."
    )


def translations_path(value):
    if value:
        return Path(value)
    candidate = Path(__file__).parent / "translations/zh-CN.json"
    if candidate.is_file():
        return candidate
    raise ValueError(
        "No bundled translation catalog in this release. Pass --translation to an authorized local catalog."
    )


def main(argv=None):
    if not __debug__:
        raise RuntimeError(
            "Run Python without -O; binary validation must stay enabled."
        )
    parser = argparse.ArgumentParser(
        prog="magicka2-zh",
        description="Native localization toolkit for Steam Magicka 2 (Windows build 3982521).",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--game", type=Path, help="Steam installation (automatic discovery by default)"
    )
    parser.add_argument(
        "--state-dir",
        type=Path,
        default=default_state(),
        help="Local backup and staging directory",
    )
    subs = parser.add_subparsers(dest="command", required=True)
    for cmd in ("build", "apply"):
        p = subs.add_parser(
            cmd,
            help="Generate local bundles"
            if cmd == "build"
            else "Build and install on a closed game",
        )
        p.add_argument(
            "--translation",
            help="UTF-8 JSON catalog keyed by eight-digit hexadecimal IDs",
        )
        p.add_argument(
            "--font", action="append", help="Local font path; repeat for fallbacks"
        )
        p.add_argument(
            "--original-dir",
            type=Path,
            help="Directory containing verified original data/ bundles (for build only)",
        )
    p = subs.add_parser(
        "extract", help="Extract original English string IDs locally, for translators"
    )
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--original-dir", type=Path)
    p = subs.add_parser(
        "validate", help="Check local translation completeness and control tokens"
    )
    p.add_argument("--translation", required=True, type=Path)
    p.add_argument("--original-dir", type=Path)
    subs.add_parser("install", help="Install an already prepared stage")
    subs.add_parser("restore", help="Restore the verified original resource files")
    try:
        a = parser.parse_args(argv)
        source = getattr(a, "original_dir", None)
        game = a.game or (
            None
            if source and a.command in ("build", "extract", "validate")
            else detect_game()
        )
        state = a.state_dir.resolve()
        if game and state.is_relative_to(game.resolve()):
            raise ValueError("Keep --state-dir outside the game installation.")
        source = source or game
        stage = state / "stage"
        if a.command == "extract":
            entries = source_strings(source)
            a.output.parent.mkdir(parents=True, exist_ok=True)
            with a.output.open("x", encoding="utf-8") as f:
                json.dump(entries, f, ensure_ascii=False, indent=2)
            print(
                "Extracted",
                len(entries),
                "entries to",
                a.output,
                "(local input only; do not redistribute original texts).",
            )
        elif a.command == "validate":
            n = validate(source_strings(source), read_translation(a.translation))
            print("PASS:", n, "entries and format tokens")
        elif a.command in ("build", "apply"):
            build(source, translations_path(a.translation), choose_font(a.font), stage)
            if a.command == "apply":
                install(game, stage, state)
        elif a.command == "install":
            install(game, stage, state)
        else:
            restore(game, state)
    except (
        ValueError,
        OSError,
        AssertionError,
        KeyError,
        RuntimeError,
        struct.error,
    ) as e:
        print("ERROR:", e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
