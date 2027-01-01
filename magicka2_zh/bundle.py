"""Read, rebuild and verify Magicka 2 native resource bundles."""

import hashlib, struct, zlib


def sha(b):
    return hashlib.sha256(b).hexdigest()


def hash_file(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_bundle(p):
    with p.open("rb") as h:
        header = h.read(12)
        magic, size, res = struct.unpack("<III", header)
        assert magic == 0xF0000004
        d = bytearray()
        while len(d) < size:
            n = struct.unpack("<I", h.read(4))[0]
            assert 0 < n <= 65536
            b = h.read(n)
            assert len(b) == n
            raw = b if n == 65536 else zlib.decompress(b)
            assert len(raw) == 65536
            d.extend(raw)
        assert not h.read(1)
        del d[size:]
        return header, d


def write_bundle(p, header, raw):
    temp = p.with_name(p.name + ".tmp")
    if temp.exists():
        raise FileExistsError(temp)
    with temp.open("xb") as f:
        f.write(header[:4] + struct.pack("<I", len(raw)) + header[8:])
        for off in range(0, len(raw), 65536):
            block = bytes(raw[off : off + 65536]).ljust(65536, b"\0")
            comp = zlib.compress(block, 6)
            v = comp if len(comp) < 65536 else block
            f.write(struct.pack("<I", len(v)))
            f.write(v)
    temp.replace(p)
    verified_header, verified = read_bundle(p)
    assert (
        verified == raw
        and verified_header[:4] == header[:4]
        and verified_header[8:] == header[8:]
    )


def records(d):
    count = struct.unpack_from("<I", d)[0]
    start = 260 + count * 16
    off = start
    for i in range(count):
        typ, nm = struct.unpack_from("<QQ", d, 260 + i * 16)
        t, n, nv, pad = struct.unpack_from("<QQII", d, off)
        assert (typ, nm) == (t, n)
        tab = off + 24
        payload = tab + nv * 12
        vs = []
        for j in range(nv):
            lang, length, p = struct.unpack_from("<III", d, tab + j * 12)
            assert payload + length <= len(d)
            vs.append((lang, p, payload, length))
            payload += length
        yield typ, nm, pad, off, payload, vs
        off = payload
    assert off == len(d)


def parse_strings(b):
    magic, n = struct.unpack_from("<II", b)
    assert magic == 0x3E85F3AE
    result = []
    for i in range(n):
        k, off = struct.unpack_from("<II", b, 8 + i * 8)
        assert 8 + n * 8 <= off < len(b)
        end = b.index(0, off)
        result.append((k, bytes(b[off:end]).decode("utf8")))
    assert len(set(k for k, _ in result)) == n
    return result


def build_strings(old, src, zh):
    rows = parse_strings(old)
    assert {f"{k:08X}": v for k, v in rows} == src
    tab = bytearray(struct.pack("<II", 0x3E85F3AE, len(rows)))
    payload = bytearray()
    off = 8 + len(rows) * 8
    for k, v in rows:
        s = zh[f"{k:08X}"].encode("utf8")
        assert b"\0" not in s
        tab += struct.pack("<II", k, off + len(payload))
        payload += s + b"\0"
    result = tab + payload
    assert {f"{k:08X}": v for k, v in parse_strings(result)} == zh
    return result


def rebuild(d, replacements):
    count = struct.unpack_from("<I", d)[0]
    out = bytearray(d[: 260 + count * 16])
    actual = set()
    untouched = 0
    for typ, nm, pad, off, end, vs in records(d):
        keys = [(typ, nm, lang) for lang, _, _, _ in vs]
        if not any(k in replacements for k in keys):
            out += d[off:end]
            untouched += 1
            continue
        out += struct.pack("<QQII", typ, nm, len(vs), pad)
        payloads = []
        for lang, p, pos, l in vs:
            key = (typ, nm, lang)
            data = (
                replacements[key]
                if key in replacements
                else memoryview(d)[pos : pos + l]
            )
            if key in replacements:
                actual.add(key)
            out += struct.pack("<III", lang, len(data), p)
            payloads.append(data)
        for data in payloads:
            out += data
    assert actual == set(replacements)
    # Compare all variant identities and hashes outside the requested resources.
    ro = list(records(d))
    rn = list(records(out))
    assert len(ro) == len(rn)
    for a, b in zip(ro, rn):
        assert a[:3] == b[:3] and len(a[-1]) == len(b[-1])
        for va, vb in zip(a[-1], b[-1]):
            assert va[:2] == vb[:2]
            k = (a[0], a[1], va[0])
            expected = (
                replacements[k]
                if k in replacements
                else memoryview(d)[va[2] : va[2] + va[3]]
            )
            assert bytes(memoryview(out)[vb[2] : vb[2] + vb[3]]) == expected
    print(
        "validated untouched resources:",
        untouched,
        "replacements",
        len(actual),
        flush=True,
    )
    return out
