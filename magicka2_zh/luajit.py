"""LuaJIT 2.0 bytecode parser used for exact prototype validation."""

from pathlib import Path
import sys, struct, zlib

OP = "ISLT ISGE ISLE ISGT ISEQV ISNEV ISEQS ISNES ISEQN ISNEN ISEQP ISNEP ISTC ISFC IST ISF MOV NOT UNM LEN ADDVN SUBVN MULVN DIVVN MODVN ADDNV SUBNV MULNV DIVNV MODNV ADDVV SUBVV MULVV DIVVV MODVV POW CAT KSTR KCDATA KSHORT KNUM KPRI KNIL UGET USETV USETS USETN USETP UCLO FNEW TNEW TDUP GGET GSET TGETV TGETS TGETB TSETV TSETS TSETB TSETM CALLM CALL CALLMT CALLT ITERC ITERN VARG ISNEXT RETM RET RET0 RET1 FORI JFORI FORL IFORL JFORL ITERL IITERL JITERL LOOP ILOOP JLOOP JMP FUNCF IFUNCF JFUNCF FUNCV IFUNCV JFUNCV FUNCC FUNCCW".split()


class R:
    def __init__(self, s):
        self.s = s
        self.i = 0

    def take(self, n):
        a = self.s[self.i : self.i + n]
        self.i += n
        assert len(a) == n
        return a

    def u(self):
        n = 0
        sh = 0
        while True:
            a = self.take(1)[0]
            n |= (a & 127) << sh
            sh += 7
            if a < 128:
                return n

    def t(self):
        o = self.i
        t = self.u()
        if t >= 5:
            return self.take(t - 5).decode("utf8", "replace")
        if t == 3:
            return ("int", self.u(), o + 8)
        if t == 4:
            return (
                "num",
                struct.unpack("<d", struct.pack("<II", self.u(), self.u()))[0],
                o + 8,
            )
        return [None, False, True][t]

    def kg(self):
        t = self.u()
        if t >= 5:
            return self.take(t - 5).decode("utf8", "replace")
        if t == 0:
            return "<child>"
        if t == 1:
            a, h = self.u(), self.u()
            return [
                [self.t() for _ in range(a)],
                [(self.t(), self.t()) for _ in range(h)],
            ]
        return [self.u() for _ in range(4 if t == 4 else 2)]


def load_bundle(p):
    f = p.open("rb")
    magic, size, _ = struct.unpack("<III", f.read(12))
    assert magic == 0xF0000004
    b = bytearray()
    while len(b) < size:
        n = struct.unpack("<I", f.read(4))[0]
        s = f.read(n)
        b += s if n == 65536 else zlib.decompress(s)
    return bytes(b[:size])


def records(b):
    count = struct.unpack_from("<I", b)[0]
    off = 260 + count * 16
    while off < len(b):
        t, n, nv, p = struct.unpack_from("<QQII", b, off)
        off += 24
        va = [struct.unpack_from("<III", b, off + i * 12) for i in range(nv)]
        off += 12 * nv
        for lang, length, p in va:
            yield t, n, lang, off, b[off : off + length]
            off += length
    assert off == len(b)


def protos(s):
    rr = R(s[8:])
    assert rr.take(4) == b"\x1bLJ\x01"
    assert rr.u() == 0
    name = rr.take(rr.u())
    while True:
        sz = rr.u()
        if not sz:
            break
        e = rr.i + sz
        fl, np, fs, uv = rr.take(4)
        kgc, kn, nbc, dbg = rr.u(), rr.u(), rr.u(), rr.u()
        line, ln = (rr.u(), rr.u()) if dbg else (0, 0)
        start = rr.i + 8
        ins = [struct.unpack("<I", rr.take(4))[0] for _ in range(nbc)]
        rr.take(uv * 2)
        ks = [rr.kg() for _ in range(kgc)][::-1]
        nums = []
        for i in range(kn):
            n = rr.u()
            nums.append(
                struct.unpack("<d", struct.pack("<II", n >> 1, rr.u()))[0]
                if n & 1
                else struct.unpack("<i", struct.pack("<I", n >> 1))[0]
            )
        rr.take(dbg)
        assert rr.i == e
        yield line, start, ins, ks, nums


def disasm(s, term=None):
    for line, start, ins, ks, nums in protos(s):
        if term and not any(term in repr(k) for k in ks):
            continue
        print("LINE", line, "constants", ks, "nums", nums)
        for i, v in enumerate(ins, 1):
            op = OP[v & 255]
            a = v >> 8 & 255
            b = v >> 24
            c = v >> 16 & 255
            d = v >> 16
            x = ""
            if op in ["KSTR", "GGET", "GSET", "ISEQS", "ISNES", "USETS"]:
                x = repr(ks[d])
            if op in ["TGETS", "TSETS"]:
                x = repr(ks[c])
            if op in ["JMP", "UCLO", "LOOP", "FORI", "FORL", "ITERL", "ISNEXT"]:
                x = "->" + str(i + 1 + d - 32768)
            if op in ["KNUM", "ISEQN", "ISNEN"]:
                x = repr(nums[d])
            if op in ["ADDVN", "SUBVN", "MULVN", "DIVVN", "MODVN"]:
                x = repr(nums[c])
            print(start + 4 * (i - 1), i, op, a, b, c, d, x)
