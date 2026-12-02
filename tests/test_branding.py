"""Branding checks for Jacktook Radar.

Run: python3 -m unittest discover -s tests -v
"""
import glob
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def src(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


class DialogTitles(unittest.TestCase):
    def test_dialogs_use_addon_name_not_a_hardcoded_title(self):
        code = src("burst/burst.py")
        self.assertNotIn("Burst[/COLOR]", code)
        titles = re.findall(r"\.create\(([^,]+),", code)
        self.assertEqual(len(titles), 3, titles)
        for title in titles:
            self.assertTrue(title.strip().startswith("ADDON_NAME"), title)


class Catalogs(unittest.TestCase):
    def test_catalogs_do_not_mention_burst(self):
        catalogs = glob.glob(os.path.join(REPO, "resources", "language", "*", "strings.po"))
        catalogs.append(os.path.join(REPO, "resources", "language", "messages.pot"))
        self.assertGreater(len(catalogs), 1)
        for catalog in catalogs:
            with open(catalog, encoding="utf-8") as f:
                hits = [line for line in f if "burst" in line.lower()]
            self.assertEqual(hits, [], catalog)


if __name__ == "__main__":
    unittest.main()
