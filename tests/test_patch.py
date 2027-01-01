import hashlib, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from magicka2_zh import patch as m


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ValidationTests(unittest.TestCase):
    def test_format_validation(self):
        src = {
            "00000001": "Hi #sample; [P=0.5][K=activate] %s",
            "00000002": "[c]hello[/c]",
        }
        zh = {
            "00000001": "嗨 #sample; [P=0.5][K=activate] %s",
            "00000002": "[c]你好[/c]",
        }
        self.assertEqual(m.validate(src, zh), 2)
        for bad in (
            {**zh, "00000001": "no placeholders"},
            {"00000002": zh["00000002"]},
        ):
            with self.assertRaises(ValueError):
                m.validate(src, bad)

    def test_intro_line_break_no_content_loss(self):
        s = "这是一段纯合成文本，用于检验长字幕断行是否会造成任何文字内容丢失。" * 3
        x = m.wrap_intro(s)
        self.assertEqual(x.replace("\n", ""), s)
        self.assertLessEqual(max(map(len, x.splitlines())), 29)

    def test_unknown_manifest(self):
        with self.assertRaises(ValueError):
            m.validate_manifest({"format": 1, "build_id": "wrong", "files": []})


class InstallerTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.game = self.root / "game"
        self.stage = self.root / "stage"
        self.state = self.root / "state"
        (self.game / "data").mkdir(parents=True)
        self.stage.mkdir()
        self.stock = {n: ("original-" + n).encode() for n in ("a", "b", "c")}
        self.new = {n: ("patched-" + n).encode() for n in self.stock}
        self.manifest = {"format": 1, "build_id": m.BUILD_ID, "files": []}
        for name, old in self.stock.items():
            (self.game / "data" / name).write_bytes(old)
            (self.stage / name).write_bytes(self.new[name])
            self.manifest["files"].append(
                {
                    "name": name,
                    "original_sha256": digest(old),
                    "patched_sha256": digest(self.new[name]),
                }
            )
        m.atomic_json(self.stage / "manifest.json", self.manifest)
        p = patch.multiple(
            m, ORIGINAL={n: digest(v) for n, v in self.stock.items()}, ENGINE={}
        )
        p.start()
        self.addCleanup(p.stop)
        p = patch.object(m, "check_game_closed", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def test_install_restore_and_idempotence(self):
        m.install(self.game, self.stage, self.state)
        m.install(self.game, self.stage, self.state)
        for n, expected in self.new.items():
            self.assertEqual((self.game / "data" / n).read_bytes(), expected)
        m.restore(self.game, self.state)
        for n, expected in self.stock.items():
            self.assertEqual((self.game / "data" / n).read_bytes(), expected)

    def test_unknown_modification_refused(self):
        (self.game / "data" / "a").write_bytes(b"unknown")
        with self.assertRaises(ValueError):
            m.install(self.game, self.stage, self.state)
        self.assertEqual((self.game / "data" / "a").read_bytes(), b"unknown")
        self.assertEqual((self.game / "data" / "b").read_bytes(), self.stock["b"])

    def test_bad_stage_hash_refused(self):
        (self.stage / "a").write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            m.install(self.game, self.stage, self.state)
        self.assertEqual((self.game / "data" / "a").read_bytes(), self.stock["a"])

    def test_rollback_on_failure(self):
        original_copy = m.atomic_copy

        def copy(s, t):
            if (
                t.resolve() == (self.game / "data" / "b").resolve()
                and s.resolve() == (self.stage / "b").resolve()
            ):
                raise OSError("synthetic failure")
            original_copy(s, t)

        with patch.object(m, "atomic_copy", copy):
            with self.assertRaises(OSError):
                m.install(self.game, self.stage, self.state)
        for name, expected in self.stock.items():
            self.assertEqual((self.game / "data" / name).read_bytes(), expected)


if __name__ == "__main__":
    unittest.main()
