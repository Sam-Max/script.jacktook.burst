"""Checks for the deprecated script.jacktook.burst stub addon (legacy/).

Run: python3 -m unittest discover -s tests -v
"""
import os
import py_compile
import tempfile
import unittest
import xml.etree.ElementTree as ET

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STUB = os.path.join(REPO, "legacy", "script.jacktook.burst")


def version_tuple(value):
    return tuple(int(part) for part in value.split("."))


class LegacyStubTest(unittest.TestCase):
    def setUp(self):
        self.root = ET.parse(os.path.join(STUB, "addon.xml")).getroot()

    def test_id(self):
        self.assertEqual(self.root.get("id"), "script.jacktook.burst")

    def test_version_greater_than_main_addon(self):
        main = ET.parse(os.path.join(REPO, "addon.xml")).getroot()
        self.assertGreater(version_tuple(self.root.get("version")),
                           version_tuple(main.get("version")))

    def test_requires_radar(self):
        imports = {i.get("addon"): i for i in self.root.iter("import")}
        self.assertIn("script.jacktook.radar", imports)
        self.assertNotEqual(imports["script.jacktook.radar"].get("optional"), "true")

    def test_lifecyclestate_deprecated(self):
        metadata = [e for e in self.root.findall("extension")
                    if e.get("point") == "xbmc.addon.metadata"]
        self.assertEqual(len(metadata), 1)
        states = metadata[0].findall("lifecyclestate")
        self.assertEqual(len(states), 1)
        self.assertEqual(states[0].get("type"), "deprecated")
        self.assertTrue((states[0].text or "").strip())

    def test_default_py_compiles(self):
        path = os.path.join(STUB, "default.py")
        self.assertTrue(os.path.isfile(path))
        with tempfile.TemporaryDirectory() as tmp:
            py_compile.compile(path, cfile=os.path.join(tmp, "default.pyc"), doraise=True)

    def test_icon_exists(self):
        self.assertTrue(os.path.isfile(os.path.join(STUB, "icon.png")))


if __name__ == "__main__":
    unittest.main()
