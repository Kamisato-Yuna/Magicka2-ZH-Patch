"""Surgical, hash-guarded UI bytecode patches, rebuilt from local resources."""

import struct, sys
from pathlib import Path
from .luajit import R, OP, protos


def uleb(n):
    out = bytearray()
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def ins(op, a, d=0, b=None, c=None):
    return (
        struct.pack("<I", OP.index(op) | (a << 8) | (d << 16))
        if b is None
        else bytes((OP.index(op), a, c, b))
    )


def pack_jump(op, a, index, target):
    return ins(op, a, 32768 + target - index - 1)


def parse_body(body):
    rr = R(body)
    head = rr.take(4)
    kgc, kn, nbc, dbg = [rr.u() for _ in range(4)]
    line, ln = (rr.u(), rr.u()) if dbg else (0, 0)
    code = [rr.take(4) for _ in range(nbc)]
    uv = rr.take(head[3] * 2)
    raw = []
    names = []
    for i in range(kgc):
        start = rr.i
        names.append(rr.kg())
        raw.append(body[start : rr.i])
    nums = body[rr.i : len(body) - dbg] if dbg else body[rr.i :]
    debug = body[len(body) - dbg :] if dbg else b""
    return dict(
        head=head,
        kgc=kgc,
        kn=kn,
        nbc=nbc,
        dbg=dbg,
        line=line,
        ln=ln,
        code=code,
        uv=uv,
        raw=raw,
        names=names,
        nums=nums,
        debug=debug,
    )


def body_bytes(x):
    debug = x["debug"]
    prefix = x["head"] + b"".join(
        uleb(v) for v in [len(x["raw"]), x["kn"], len(x["code"]), len(debug)]
    )
    if debug:
        prefix += uleb(x["line"]) + uleb(x["ln"])
    return (
        prefix + b"".join(x["code"]) + x["uv"] + b"".join(x["raw"]) + x["nums"] + debug
    )


def kstr(s):
    b = s.encode("utf8")
    return uleb(len(b) + 5) + b


def op_at(x, i):
    return OP[x["code"][i - 1][0]]


def patch_localizer(x):
    # set_language native branch: add English as a second entry into the SC break rules,
    # leaving actual resource language and all other language branches untouched.
    assert x["line"] == 89 and x["nbc"] == 63
    names = x["names"][::-1]
    assert names[5:8] == ["zh_tw", "zh_cn", "ko"]
    assert [op_at(x, i) for i in [12, 13, 21, 22, 23, 29, 30, 31, 38]] == [
        "ISNES",
        "JMP",
        "ISNES",
        "JMP",
        "UGET",
        "JMP",
        "ISNES",
        "JMP",
        "GGET",
    ]
    en = len(names)
    x["raw"].insert(0, kstr("en"))
    at = 21
    add = 2

    def mapped(i):
        return i + add if i >= at else i

    code = []
    for i, bc in enumerate(x["code"], 1):
        if i == at:
            code.append(ins("ISEQS", 1, en))
            code.append(pack_jump("JMP", 2, at + 1, mapped(23)))
        name = OP[bc[0]]
        if name in ["JMP", "UCLO", "LOOP", "FORI", "FORL", "ITERL", "ISNEXT"]:
            target = i + 1 + int.from_bytes(bc[2:], "little") - 32768
            newtarget = at if target == at else mapped(target)
            bc = pack_jump(name, bc[1], mapped(i), newtarget)
        code.append(bc)
    assert len(code) == 65
    x["code"] = code
    # This prototype gains 2 instructions. Retain no stale debug PC ranges.
    x["debug"] = b""
    return x


def insert_at(x, at, new_code):
    # Map all existing control flow targets, including jumps from before and after insertion.
    add = len(new_code)

    def mapped(i):
        return i + add if i >= at else i

    code = []
    for i, bc in enumerate(x["code"], 1):
        if i == at:
            code.extend(new_code)
        name = OP[bc[0]]
        if name in [
            "JMP",
            "UCLO",
            "LOOP",
            "FORI",
            "JFORI",
            "FORL",
            "IFORL",
            "JFORL",
            "ITERL",
            "IITERL",
            "JITERL",
            "ISNEXT",
            "ILOOP",
            "JLOOP",
        ]:
            t = i + 1 + int.from_bytes(bc[2:], "little") - 32768
            nt = at if t == at else mapped(t)
            bc = pack_jump(name, bc[1], mapped(i), nt)
        code.append(bc)
    x["code"] = code
    x["debug"] = b""
    return x


def patch_dialogue_width(x):
    assert x["line"] == 567 and x["nbc"] == 246
    assert [op_at(x, i) for i in [107, 108, 109, 110]] == [
        "TGETS",
        "TGETS",
        "TSETS",
        "UGET",
    ]
    assert x["names"][::-1][32] == "max_width"
    # In the patched English locale only, cap the existing scripted maximum at 26 full-width characters.
    km = len(x["raw"])
    x["raw"].insert(0, kstr("LocalizationManager"))
    kl = len(x["raw"])
    x["raw"].insert(0, kstr("language"))
    ke = len(x["raw"])
    x["raw"].insert(0, kstr("en"))
    at = 109
    target = 117
    extra = [
        ins("GGET", 20, km),
        ins("TGETS", 20, b=20, c=kl),
        ins("ISNES", 20, ke),
        pack_jump("JMP", 21, at + 3, target),
        ins("KSHORT", 20, 26),
        ins("ISGE", 20, 19),
        pack_jump("JMP", 21, at + 6, target),
        ins("MOV", 19, 20),
    ]
    return insert_at(x, at, extra)


def patch_dialogue(x):
    # Check actual newline-rule availability instead of changing global is_asian,
    # which would change the game's selection of fonts, account input and unrelated UI.
    line = x["line"]
    assert line in (250, 343)
    i, r, k = (74, 11, 11) if line == 250 else (230, 29, 23)
    assert x["names"][::-1][k] == "is_asian"
    assert [op_at(x, j) for j in [i - 1, i, i + 1, i + 2, i + 3]] == [
        "GGET",
        "MOV",
        "TGETS",
        "CALL",
        "ISF",
    ]
    x["raw"][len(x["raw"]) - 1 - k] = kstr("char_ok_for_newline_end_table")
    x["code"][i - 1] = ins("TGETS", r, b=r, c=k)
    x["code"][i] = ins("MOV", r, r)
    x["code"][i + 1] = ins("MOV", r, r)
    if line == 343:
        # CJK branch originally removes a prefix via string.gsub, which treats
        # punctuation (% . - etc.) as patterns and can repeat without progress.
        # Prefix is produced by UTF-8 substring of that exact original chunk.
        # Remove it by byte count instead, preserving all literal characters.
        assert [op_at(x, j) for j in range(235, 244)] == [
            "GGET",
            "TGETS",
            "MOV",
            "MOV",
            "KSTR",
            "KSHORT",
            "CALL",
            "IST",
            "JMP",
        ]
        assert x["names"][::-1][21] == "sub"
        x["code"][235] = ins("TGETS", 29, b=29, c=21)
        x["code"][237] = ins("LEN", 31, 27)
        x["code"][238] = ins("ADDVN", 31, b=31, c=1)
        x["code"][239] = ins("CALL", 29, b=2, c=3)
        x["code"][240] = ins("MOV", 29, 29)
    return x


def patch_chunk(record, kind):
    assert record[8:12] == b"\x1bLJ\x01"
    rr = R(record[8:])
    rr.take(4)
    flags = rr.u()
    assert flags == 0
    rr.take(rr.u())
    head = record[8 : 8 + rr.i]
    parts = []
    count = 0
    while True:
        start = rr.i
        n = rr.u()
        if not n:
            assert rr.i == len(rr.s)
            parts.append(rr.s[start : rr.i])
            break
        body = rr.take(n)
        x = parse_body(body)
        if (kind == "localizer" and x["line"] == 89) or (
            kind == "dialogue" and x["line"] in (250, 343, 567)
        ):
            body = body_bytes(
                patch_localizer(x)
                if kind == "localizer"
                else (
                    patch_dialogue_width(x) if x["line"] == 567 else patch_dialogue(x)
                )
            )
            parts.append(uleb(len(body)) + body)
            count += 1
        else:
            parts.append(rr.s[start : rr.i])
    assert count == (1 if kind == "localizer" else 3)
    blob = head + b"".join(parts)
    result = struct.pack("<I", len(blob)) + record[4:8] + blob
    # Native-format parser round trip both original and new bytecode (all protos and uleb fields).
    old = list(protos(record))
    new = list(protos(result))
    assert len(old) == len(new)
    return result
