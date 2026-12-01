"""Addon id checks for Jacktook Radar.

Run: python3 -m unittest discover -s tests -v
"""
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_ID = "script.jacktook.burst"
REPO_URL = "github.com/Sam-Max/" + OLD_ID
# The old id may only survive where it is intentional: the one-time migration,
# the deprecated legacy stub and the tests. The GitHub repository keeps its name.
OLD_ID_ALLOWED = ("burst/migration.py", "legacy" + os.sep, "tests" + os.sep)
TEXT_EXT = (".py", ".xml", ".po", ".pot", ".json", ".md", ".txt", ".cfg", ".sh")
SKIP_DIRS = ("__pycache__", "site-packages", "odd")


def src(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


class AddonId(unittest.TestCase):
    def test_old_id_only_where_intended(self):
        leftovers = []
        for root, dirs, files in os.walk(REPO):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS]
            for name in files:
                rel = os.path.relpath(os.path.join(root, name), REPO)
                if not name.endswith(TEXT_EXT) or rel.startswith(OLD_ID_ALLOWED):
                    continue
                for n, line in enumerate(src(rel).splitlines(), 1):
                    if OLD_ID in line.replace(REPO_URL, ""):
                        leftovers.append("%s:%d" % (rel, n))
        self.assertEqual(leftovers, [])


if __name__ == "__main__":
    unittest.main()
