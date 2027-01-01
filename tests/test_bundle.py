import struct
import tempfile
import unittest
from pathlib import Path
from magicka2_zh.bundle import (
    read_bundle,
    write_bundle,
    records,
    rebuild,
    parse_strings,
    build_strings,
)
from magicka2_zh.layout import uleb, ins, pack_jump
from magicka2_zh.luajit import R


def bundle_fixture():
    rows = [(1, 11, [(0, 3, b"abc"), (1, 7, b"def")]), (2, 22, [(0, 0, b"xyz")])]
    raw = bytearray(struct.pack("<I", len(rows)) + bytes(256))
    for ty, name, _ in rows:
        raw += struct.pack("<QQ", ty, name)
    for ty, name, variants in rows:
        raw += struct.pack("<QQII", ty, name, len(variants), 0)
        raw += b"".join(
            struct.pack("<III", lang, len(data), pad) for lang, pad, data in variants
        )
        raw += b"".join(data for lang, pad, data in variants)
    return raw


class BundleTests(unittest.TestCase):
    def test_roundtrip_and_variant_isolation(self):
        raw = bundle_fixture()
        edited = rebuild(raw, {(1, 11, 0): b"new payload"})
        old = list(records(raw))
        new = list(records(edited))
        self.assertEqual(len(old), len(new))
        for row, expected in zip(new, [[b"new payload", b"def"], [b"xyz"]]):
            self.assertEqual(
                [bytes(edited[p : p + n]) for _, _, p, n in row[-1]], expected
            )
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bundle"
            header = struct.pack("<III", 0xF0000004, len(raw), 0)
            write_bundle(p, header, edited)
            self.assertEqual(read_bundle(p)[1], edited)

    def test_string_index(self):
        a = b"Hello!"
        original = struct.pack("<IIII", 0x3E85F3AE, 1, 10, 16) + a + b"\0"
        source = {"0000000A": "Hello!"}
        zh = {"0000000A": "你好！"}
        out = build_strings(original, source, zh)
        self.assertEqual(parse_strings(out), [(10, "你好！")])

    def test_bytecode_encoding(self):
        for n in (0, 1, 127, 128, 999, 2**31):
            self.assertEqual(R(uleb(n)).u(), n)
        bc = pack_jump("JMP", 2, 10, 25)
        self.assertEqual(int.from_bytes(bc[2:], "little"), 32768 + 14)
        self.assertEqual(len(ins("KSHORT", 1, 24)), 4)


if __name__ == "__main__":
    unittest.main()
