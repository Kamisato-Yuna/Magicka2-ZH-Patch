"""Version-locked local patch builder/installer. No game assets shipped."""

from __future__ import annotations
import collections, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from .bundle import (
    read_bundle,
    write_bundle,
    records,
    parse_strings,
    build_strings,
    rebuild,
    hash_file,
)
from .font import font_cmaps, required_codepoints, extend_font
from .layout import patch_chunk

APP_ID = 238370
BUILD_ID = "3982521"
STRINGS = "dd5d5b00fde9b0fb"
FONTS = "ec181385e7000cf1"
SCRIPTS = "171e8b0d2241eb79"
ORIGINAL = {
    STRINGS: "3b9ae6cf1758d843ecab8e3911558e608c435b26e00334f2cfd304f995f11c02",
    FONTS: "7514f591c4d6b377233fffc437c3a897e0dc54c2028f6ff2e63b079e5ce99198",
    SCRIPTS: "dabffd0e4b11f91a21ee118f577721f0b95ef756aed1991f303cced587f4e8df",
}
ENGINE = {
    "engine/Magicka2.exe": "5a4acb89eeea0695b858d25d1c29b64d79380bf7609fe653dfe8b3f7086b7130",
    "engine/PhysX3_x86.dll": "ff33e1ae87b0edd01b50ad4dc243a409529231adfd200f945e73e004f9e7f867",
}
STR_TYPE = 0x0D972BAB10B40FD3
FONT_TYPE = 0x9EFE0A916AAE7880
TEX_TYPE = 0xCD4238C6A0C69E32
LUA_TYPE = 0xA14E8DFA2CD117E2
FONT_NAMES = {0x1D71194CE5DDA470, 0x360D69F4A178EA3A, 0xF8E6913F3775B6F6}
SCRIPT_NAMES = {
    0x1473BA2B26DD5B4C: "localizer",
    0x7B705DC8C43FA1F1: "dialogue",
    0x2CF10B4D7D57CA00: "video",
}
INTRO_IDS = set(
    "2C7BB8DE 8F3E92AF CD1F0C2C BE5FBF7E F6BC306F 35F18F34 D5F65C9D 55F01DD5 4F261D46 41A211CD 50FC5E44 670E322B EE9A8E33 273BDC51 72577C99 A2750904 8D017EF7".split()
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verified_file(path, expected):
    require(
        path.is_file() and hash_file(path) == expected,
        f"Unsupported or modified file: {path.name}",
    )


def verify_original(source):
    for name, expected in ORIGINAL.items():
        verified_file(source / "data" / name, expected)


def source_strings(source):
    p = source / "data" / STRINGS
    verified_file(p, ORIGINAL[STRINGS])
    _, data = read_bundle(p)
    matches = []
    for ty, nm, _, _, _, variants in records(data):
        if ty == STR_TYPE:
            for lang, _, pos, length in variants:
                if lang == 0:
                    matches.append(
                        {
                            f"{k:08X}": v
                            for k, v in parse_strings(data[pos : pos + length])
                        }
                    )
    require(len(matches) == 1 and len(matches[0]) == 2751, "Unexpected string table.")
    return matches[0]


def validate(source, translations):
    require(
        isinstance(translations, dict), "Translation file must contain a JSON object."
    )
    missing = set(source) - set(translations)
    extra = set(translations) - set(source)
    require(
        not missing and not extra,
        f"Translation key mismatch: {len(missing)} missing, {len(extra)} extra.",
    )
    patterns = {
        "references": r"#[a-zA-Z0-9_]+;",
        "controls": r"\[(?:/?[cB]|[KI]=[^\]\r\n]+|LOC:[^\]\r\n]+)\]",
        "pauses": r"\[P=[^\]]+\]",
        "printf": r"%(?:\d+\$)?(?:[-+ #0]*\d*(?:\.\d+)?)?[sdif]",
    }
    issues = []
    for key, original in source.items():
        new = translations[key]
        if not isinstance(new, str) or "\0" in new:
            issues.append((key, "invalid string"))
            continue
        for name, pattern in patterns.items():
            a, b = re.findall(pattern, original), re.findall(pattern, new)
            if name in ("references", "controls"):
                a, b = collections.Counter(a), collections.Counter(b)
            if a != b:
                issues.append((key, name))
        for tag in ("c", "B"):
            if original.count(f"[{tag}]") - original.count(f"[/{tag}]") != new.count(
                f"[{tag}]"
            ) - new.count(f"[/{tag}]"):
                issues.append((key, "unbalanced formatting"))
    require(not issues, f"{len(issues)} placeholder/tag issues: {issues[:20]}")
    return len(source)


def wrap_intro(text, max_chars=29):
    if "\n" in text or len(text) <= max_chars:
        return text
    lines = []
    while len(text) > max_chars:
        cuts = [
            i + 1
            for i, ch in enumerate(text[:max_chars])
            if ch in "，。！？；：、,.!?;:" and i + 1 >= 14
        ]
        cut = cuts[-1] if cuts else max_chars
        while cut > 14 and text[cut] in "，。！？；：、）》」』】":
            cut -= 1
        lines.append(text[:cut])
        text = text[cut:]
    lines.append(text)
    return "\n".join(lines)


def read_translation(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def patch_script(old, kind):
    if kind == "video":
        require(
            len(old) == 2061
            and hashlib.sha256(old).hexdigest()
            == "050c8250866163067e1b27651c978fe17d47a3930ac487685ffad1cb3a90f493",
            "Unexpected video settings bytecode.",
        )
        require(
            old[1932] == 32 and b"\x17subtitle_font_size\x03\x20" in old,
            "Unexpected subtitle field.",
        )
        new = bytearray(old)
        new[1932] = 24
        return bytes(new)
    return patch_chunk(old, kind)


def build(source, translations_path, font_paths, out):
    verify_original(source)
    require(
        not out.resolve().is_relative_to((source / "data").resolve()),
        "Stage outside the game data directory.",
    )
    english = source_strings(source)
    zh = read_translation(translations_path)
    validate(english, zh)
    zh = {k: wrap_intro(v) if k in INTRO_IDS else v for k, v in zh.items()}
    validate(english, zh)
    needed = required_codepoints(zh)
    cmaps = font_cmaps(font_paths)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"format": 1, "app_id": APP_ID, "build_id": BUILD_ID, "files": []}
    for name in (STRINGS, FONTS, SCRIPTS):
        header, data = read_bundle(source / "data" / name)
        changes = {}
        if name == STRINGS:
            for ty, nm, _, _, _, variants in records(data):
                if ty == STR_TYPE:
                    for lang, _, pos, length in variants:
                        if lang == 0:
                            changes[(ty, nm, lang)] = build_strings(
                                bytes(data[pos : pos + length]), english, zh
                            )
            require(len(changes) == 1, "Expected one English string table.")
        elif name == FONTS:
            fonts = {}
            textures = {}
            for ty, nm, _, _, _, variants in records(data):
                if nm not in FONT_NAMES or ty not in (FONT_TYPE, TEX_TYPE):
                    continue
                for lang, _, pos, length in variants:
                    if lang == 0:
                        (fonts if ty == FONT_TYPE else textures)[nm] = bytes(
                            data[pos : pos + length]
                        )
            require(
                set(fonts) == set(textures) == FONT_NAMES, "Unexpected font records."
            )
            for nm in sorted(FONT_NAMES):
                fb, tb = extend_font(fonts[nm], textures[nm], nm, needed, cmaps)
                changes[(FONT_TYPE, nm, 0)] = fb
                changes[(TEX_TYPE, nm, 0)] = tb
        else:
            for ty, nm, _, _, _, variants in records(data):
                if ty != LUA_TYPE or nm not in SCRIPT_NAMES:
                    continue
                for lang, _, pos, length in variants:
                    if lang == 0:
                        changes[(ty, nm, lang)] = patch_script(
                            bytes(data[pos : pos + length]), SCRIPT_NAMES[nm]
                        )
            require(len(changes) == 3, "Expected three Lua layout records.")
        patched = rebuild(data, changes)
        dst = out / name
        write_bundle(dst, header, patched)
        manifest["files"].append(
            {
                "name": name,
                "original_sha256": ORIGINAL[name],
                "patched_sha256": hash_file(dst),
                "records_changed": len(changes),
            }
        )
        print("Built", name, manifest["files"][-1]["patched_sha256"], flush=True)
        del data, patched, changes
    atomic_json(out / "manifest.json", manifest)
    return manifest


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=path.parent,
        prefix="manifest-",
        suffix=".tmp",
        delete=False,
    ) as f:
        tmp = Path(f.name)
        json.dump(data, f, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def atomic_copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, p = tempfile.mkstemp(dir=target.parent, prefix=target.name + ".", suffix=".tmp")
    os.close(fd)
    tmp = Path(p)
    try:
        shutil.copy2(source, tmp)
        require(hash_file(source) == hash_file(tmp), "Copy hash mismatch.")
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink()


def check_game_closed():
    require(
        sys.platform == "win32", "Installing/restoring is supported on Windows only."
    )
    proc = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq Magicka2.exe", "/FO", "CSV", "/NH"],
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    require(proc.returncode == 0, "Unable to verify game process.")
    require(b"magicka2.exe" not in proc.stdout.lower(), "Close Magicka 2 first.")


def verify_engine(game):
    for path, expected in ENGINE.items():
        verified_file(game / path, expected)


def validate_manifest(m):
    require(
        m.get("format") == 1 and m.get("build_id") == BUILD_ID,
        "Unsupported patch manifest.",
    )
    rows = m.get("files", [])
    require(
        len(rows) == 3 and {x.get("name") for x in rows} == set(ORIGINAL),
        "Invalid patch file list.",
    )
    for x in rows:
        require(
            x.get("original_sha256") == ORIGINAL[x["name"]]
            and re.fullmatch("[0-9a-f]{64}", x.get("patched_sha256", "")),
            "Invalid manifest hash.",
        )
    return rows


def install(game, stage, state):
    game = game.resolve()
    m = json.loads((stage / "manifest.json").read_text(encoding="utf-8"))
    files = validate_manifest(m)
    require(
        not state.resolve().is_relative_to(game),
        "Keep state outside the game installation.",
    )
    check_game_closed()
    verify_engine(game)
    state.mkdir(parents=True, exist_ok=True)
    receipt = state / "installed.json"
    backup = state / "backup" / "data"
    if receipt.exists():
        old = json.loads(receipt.read_text(encoding="utf-8"))
        require(
            old.get("game") == str(game), "State belongs to another game installation."
        )
    rows = []
    for x in files:
        name = x["name"]
        target = game / "data" / name
        candidate = stage / name
        require(
            target.resolve().is_relative_to(game) and target.is_file(),
            "Invalid resource location.",
        )
        verified_file(candidate, x["patched_sha256"])
        live = hash_file(target)
        require(
            live in (x["original_sha256"], x["patched_sha256"]),
            f"Unknown game modification: {name}. Restore first.",
        )
        b = backup / name
        if not b.exists():
            require(
                live == x["original_sha256"],
                "Patched file found without original backup.",
            )
            atomic_copy(target, b)
        verified_file(b, x["original_sha256"])
        rows.append((target, candidate, b, live, x["patched_sha256"]))
    atomic_json(receipt, {"game": str(game), "manifest": m})
    check_game_closed()
    done = []
    try:
        for target, candidate, b, live, desired in rows:
            check_game_closed()
            require(hash_file(target) == live, "Game changed during install.")
            if live != desired:
                atomic_copy(candidate, target)
                done.append((target, b, desired))
            verified_file(target, desired)
        verify_engine(game)
    except Exception:
        for target, b, desired in reversed(done):
            if hash_file(target) == desired:
                atomic_copy(b, target)
        raise
    print("Installed and verified. Backup:", backup)


def restore(game, state):
    game = game.resolve()
    check_game_closed()
    verify_engine(game)
    saved = json.loads((state / "installed.json").read_text(encoding="utf-8"))
    require(saved.get("game") == str(game), "Backup belongs to another installation.")
    rows = validate_manifest(saved["manifest"])
    paths = []
    for x in rows:
        name = x["name"]
        target = game / "data" / name
        b = state / "backup" / "data" / name
        require(
            target.resolve().is_relative_to(game) and target.is_file(),
            "Invalid resource location.",
        )
        verified_file(b, ORIGINAL[name])
        live = hash_file(target)
        require(
            live in (ORIGINAL[name], x["patched_sha256"]),
            f"Unknown modified resource: {name}. Stopping.",
        )
        paths.append((target, b, live))
    check_game_closed()
    for target, b, live in paths:
        check_game_closed()
        require(hash_file(target) == live, "Game changed during restore.")
        if live != hash_file(b):
            atomic_copy(b, target)
        verified_file(target, hash_file(b))
    print("Original resources restored. Backups retained.")
