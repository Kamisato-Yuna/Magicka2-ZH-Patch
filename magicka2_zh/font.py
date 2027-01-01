"""Generate additional glyphs from a user-provided font; preserve native glyphs."""

import struct, math
from pathlib import Path
from PIL import Image, ImageFont, ImageDraw
from fontTools.ttLib import TTCollection, TTFont


def font_info(b):
    size, line, base, w, h, n, k = struct.unpack_from("<5f2I", b)
    assert int(w) == w and int(h) == h
    assert 28 + n * 32 + k * 12 == len(b)
    glyphs = {
        struct.unpack_from("<I", b, 28 + j * 32)[0]: bytes(
            b[28 + j * 32 : 28 + (j + 1) * 32]
        )
        for j in range(n)
    }
    assert len(glyphs) == n
    return size, line, base, int(w), int(h), glyphs, bytes(b[28 + n * 32 :]), k


def font_cmaps(paths):
    result = []
    for p in paths:
        p = Path(p)
        if not p.is_file():
            continue
        if p.suffix.lower() == ".ttc":
            coll = TTCollection(p, lazy=True)
            cmap = set(coll.fonts[0].getBestCmap())
            coll.close()
        else:
            tt = TTFont(p, lazy=True)
            cmap = set(tt.getBestCmap())
            tt.close()
        result.append((p, cmap))
    if not result:
        raise ValueError("No readable font files supplied")
    return result


def required_codepoints(translations):
    return {
        ord(c)
        for v in translations.values()
        for c in v
        if ord(c) >= 32 and c not in "\u200b\u200c\u200d\ufeff"
    }


def extend_font(fb, tb, name, needed, cmaps, preview_dir=None):
    size, line, base, ow, oh, glyphs, kern, nk = font_info(fb)
    assert (
        tb[:4] == b"DDS "
        and struct.unpack_from("<II", tb, 12) == (oh, ow)
        and len(tb) == 128 + ow * oh * 4 + 4
    )
    add = sorted(needed - set(glyphs))
    missing = []
    byfont = {}
    for cp in add:
        p = next((p for p, cmap in cmaps if cp in cmap), None)
        if p is None:
            missing.append(cp)
        else:
            byfont[cp] = p
    assert not missing, ("No local glyphs for", [(hex(x), chr(x)) for x in missing])
    step = int(size) + 16
    w = 4096
    cols = w // step
    rows = math.ceil(len(add) / cols)
    y0 = oh + 4
    height = 1
    while height < y0 + rows * step:
        height *= 2
    assert height <= 4096
    atlas = Image.new("RGBA", (w, height), (0, 0, 0, 0))
    old = Image.frombytes(
        "RGBA", (ow, oh), bytes(tb[128 : 128 + ow * oh * 4]), "raw", "BGRA"
    )
    atlas.paste(old, (0, 0))
    assert (
        atlas.crop((0, 0, ow, oh)).tobytes("raw", "BGRA") == tb[128 : 128 + ow * oh * 4]
    )
    fonts = {
        p: ImageFont.truetype(str(p), int(size), index=0) for p in set(byfont.values())
    }
    for path, font in fonts.items():
        if "notoserif" in path.name.lower():
            try:
                axes = font.get_variation_axes()
                vals = [
                    max(a["minimum"], min(a["maximum"], 500))
                    if a["name"].decode(errors="ignore").lower() == "weight"
                    else a["default"]
                    for a in axes
                ]
                font.set_variation_by_axes(vals)
            except OSError:
                pass
    for i, cp in enumerate(add):
        font = fonts[byfont[cp]]
        ch = chr(cp)
        left, top, right, bottom = font.getbbox(ch, anchor="ls")
        gw = max(1, right - left + 4)
        gh = max(1, bottom - top + 4)
        assert gw <= step - 2 and gh <= step - 2, (hex(cp), gw, gh, step)
        x = (i % cols) * step + 2
        y = y0 + (i // cols) * step + 2
        mask = Image.new("L", (gw, gh), 0)
        ImageDraw.Draw(mask).text(
            (2 - left, 2 - top), ch, font=font, fill=255, anchor="ls"
        )
        tile = Image.new("RGBA", (gw, gh), (255, 255, 255, 0))
        tile.putalpha(mask)
        # RGB black for completely transparent pixels, as in original texture.
        blank = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
        blank.paste(tile, (0, 0), mask.point(lambda p: 255 if p else 0))
        atlas.paste(blank, (x, y))
        advance = float(font.getlength(ch))
        glyphs[cp] = struct.pack(
            "<I7f",
            cp,
            float(x),
            float(y),
            float(gw),
            float(gh),
            float(left - 2),
            float(base + top - 2),
            advance,
        )
    newfb = (
        struct.pack("<5f2I", size, line, base, float(w), float(height), len(glyphs), nk)
        + b"".join(glyphs[cp] for cp in sorted(glyphs))
        + kern
    )
    hdr = bytearray(tb[:128])
    struct.pack_into("<III", hdr, 12, height, w, w * 4)
    newtb = bytes(hdr) + atlas.tobytes("raw", "BGRA") + bytes(tb[-4:])
    parsed = font_info(newfb)
    assert needed <= set(parsed[5]) and parsed[6] == kern
    assert all(parsed[5][cp] == v for cp, v in font_info(fb)[5].items())
    assert len(newtb) == 128 + w * height * 4 + 4
    # A small proof image - only newly created glyphs.
    if preview_dir is not None:
        preview_dir.mkdir(parents=True, exist_ok=True)
        atlas.crop((0, y0, w, min(height, y0 + step * 5))).save(
            preview_dir / f"glyph-preview-{name:016x}.png"
        )
    print(
        "font",
        hex(name),
        "added",
        len(add),
        "atlas",
        ow,
        oh,
        "->",
        w,
        height,
        flush=True,
    )
    return newfb, newtb
