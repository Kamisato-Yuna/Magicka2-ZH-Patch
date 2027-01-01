"""Bundled data tests that require no proprietary game resources."""
import json
import re
import unittest
from importlib.resources import files


class BundledCatalogTest(unittest.TestCase):
    def test_complete_catalog(self):
        path = files("magicka2_zh").joinpath("translations", "zh-CN.json")
        with path.open(encoding="utf-8") as catalog:
            pairs = json.load(catalog, object_pairs_hook=list)
        self.assertEqual(len(pairs), 2751)
        self.assertEqual(len({key for key, _ in pairs}), 2751)
        for key, value in pairs:
            self.assertRegex(key, r"^[0-9A-F]{8}$")
            self.assertIsInstance(value, str)
        self.assertGreater(sum(bool(re.search(r"[\u3400-\u9fff]", v)) for _, v in pairs), 2300)

    def test_bundled_default(self):
        from magicka2_zh.cli import translations_path
        self.assertTrue(translations_path(None).is_file())
