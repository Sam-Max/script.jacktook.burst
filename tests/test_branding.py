"""Branding checks for Jacktook Radar.

Run: python3 -m unittest discover -s tests -v
"""
import glob
import os
import re
import subprocess
import unittest
from xml.etree import ElementTree

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def src(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


class DialogTitles(unittest.TestCase):
    def test_dialogs_use_addon_name_not_a_hardcoded_title(self):
        code = src("radar_engine/search.py")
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


class Layout(unittest.TestCase):
    # Vendored libraries and task notes are not Radar's own files.
    SKIP = ("resources/site-packages/", "odd/")

    def test_no_file_path_says_burst(self):
        listed = subprocess.run(["git", "-C", REPO, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                                capture_output=True, text=True)
        if listed.returncode != 0:
            self.skipTest("not a git checkout")
        paths = [p for p in listed.stdout.split("\0") if p and os.path.exists(os.path.join(REPO, p))]
        self.assertIn("addon.xml", paths)
        hits = [p for p in paths if "burst" in p.lower() and not p.startswith(self.SKIP)]
        self.assertEqual(hits, [])

    def test_addon_script_library_exists(self):
        root = ElementTree.parse(os.path.join(REPO, "addon.xml")).getroot()
        libraries = {e.get("point"): e.get("library") for e in root.iter("extension")}
        script = libraries["xbmc.python.script"]
        self.assertEqual(script, "radar.py")
        self.assertTrue(os.path.isfile(os.path.join(REPO, script)), script)


if __name__ == "__main__":
    unittest.main()
