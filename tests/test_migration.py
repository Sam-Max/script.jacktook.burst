# -*- coding: utf-8 -*-
"""Tests for the one-time migration from script.jacktook.burst (S2a).

Kodi modules are stubbed; `special://profile/` maps to a temp directory.
"""
import hashlib, importlib, os, shutil, sys, tempfile, types, unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD_URL = "special://profile/addon_data/script.jacktook.burst/"
NEW_URL = "special://profile/addon_data/script.jacktook.radar/"
MARKER = ".migrated_from_burst"
STUBBED = ("xbmc", "xbmcaddon", "xbmcvfs", "burst.migration")


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.old = os.path.join(self.root, "addon_data", "script.jacktook.burst")
        self.new = os.path.join(self.root, "addon_data", "script.jacktook.radar")
        self.set_calls = []
        self.addon_ids = []
        self.logs = []
        self.saved = {n: sys.modules.get(n) for n in STUBBED}
        test = self

        def translate(p):
            if p.startswith("special://profile/"):
                return os.path.join(self.root, p[len("special://profile/"):])
            return p

        class Addon:
            def __init__(self, id=None):
                self.id = id
                test.addon_ids.append(id)
            def getAddonInfo(self, key):
                return {"id": "script.jacktook.radar", "profile": NEW_URL}.get(key, "")
            def getSetting(self, id): return ""
            def setSetting(self, id, value): test.set_calls.append((id, value))

        def mod(name, **attrs):
            m = types.ModuleType(name); m.__dict__.update(attrs); sys.modules[name] = m

        mod("xbmc", log=lambda msg, level=0: self.logs.append(msg), LOGERROR=4, LOGINFO=1,
            translatePath=translate)
        mod("xbmcaddon", Addon=Addon)
        mod("xbmcvfs", translatePath=translate)
        sys.modules.pop("burst.migration", None)
        if REPO not in sys.path:
            sys.path.insert(0, REPO)
        self.migration = importlib.import_module("burst.migration")

    def tearDown(self):
        for n, m in self.saved.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m
        shutil.rmtree(self.root, ignore_errors=True)

    # helpers
    def write(self, base, rel, content):
        path = os.path.join(base, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(content)

    def read(self, base, rel):
        with open(os.path.join(base, rel)) as f:
            return f.read()

    def snapshot(self, base):
        out = {}
        for dirpath, _dirs, files in os.walk(base):
            for name in files:
                p = os.path.join(dirpath, name)
                with open(p, "rb") as f:
                    out[os.path.relpath(p, base)] = hashlib.sha256(f.read()).hexdigest()
        return out

    def marker(self):
        return os.path.exists(os.path.join(self.new, MARKER))

    def make_old_profile(self, settings):
        self.write(self.old, "settings.xml", settings)
        self.write(self.old, "providers/custom.json", '{"x": 1}')
        self.write(self.old, "overrides.json", '{"o": 2}')
        self.write(self.old, "cookies/common_cookies.jar", "#LWP-Cookies-2.0\n")

    # tests
    def test_v2_settings_and_files_copied_old_profile_unchanged(self):
        self.make_old_profile('<settings version="2"><setting id="a">1</setting>'
                              '<setting id="b" default="true">x</setting></settings>')
        before = self.snapshot(self.old)
        self.assertTrue(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [("a", "1")])
        self.assertEqual(self.read(self.new, "providers/custom.json"), '{"x": 1}')
        self.assertEqual(self.read(self.new, "overrides.json"), '{"o": 2}')
        self.assertEqual(self.read(self.new, "cookies/common_cookies.jar"), "#LWP-Cookies-2.0\n")
        self.assertFalse(os.path.exists(os.path.join(self.new, "settings.xml")))
        self.assertTrue(self.marker())
        self.assertEqual(self.snapshot(self.old), before)

    def test_legacy_settings_format_applied(self):
        self.make_old_profile('<settings><setting id="a" value="1"/></settings>')
        self.assertTrue(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [("a", "1")])

    def test_setting_customised_in_radar_is_kept(self):
        self.make_old_profile('<settings version="2"><setting id="a">old</setting>'
                              '<setting id="b">2</setting></settings>')
        self.write(self.new, "settings.xml",
                   '<settings version="2"><setting id="a">mine</setting></settings>')
        self.assertTrue(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [("b", "2")])

    def test_reads_radar_addon_by_explicit_id(self):
        # The public API runs inside the caller's addon: Addon() without an id
        # would migrate Burst's data into the caller's profile.
        self.make_old_profile('<settings version="2"></settings>')
        self.migration.migrate_from_burst()
        self.assertEqual(self.addon_ids, ["script.jacktook.radar"])

    def test_overrides_path_stored_as_real_path_rewritten(self):
        self.make_old_profile('<settings version="2"><setting id="overrides_path">%s/</setting>'
                              '</settings>' % self.old)
        self.assertTrue(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [("overrides_path", NEW_URL)])

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root ignores chmod 0")
    def test_unreadable_old_subfolder_no_marker(self):
        self.make_old_profile('<settings version="2"><setting id="a">1</setting></settings>')
        locked = os.path.join(self.old, "providers")
        os.chmod(locked, 0)
        try:
            self.assertFalse(self.migration.migrate_from_burst())
        finally:
            os.chmod(locked, 0o755)
        self.assertFalse(self.marker())
        self.assertEqual(self.set_calls, [])
        self.assertTrue(any("failed" in m for m in self.logs))

    def test_kodi_v2_defaults_skipped_new_profile_created(self):
        self.write(self.old, "settings.xml", '<settings version="2">'
                   '<setting id="use_yts" default="true">true</setting><setting id="use_eztv">true</setting>'
                   '<setting id="overrides_path" default="true">%s</setting></settings>' % OLD_URL)
        self.assertTrue(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [("use_eztv", "true")])
        self.assertTrue(self.marker())

    def test_binary_file_copied_byte_identical(self):
        data = os.urandom(1 << 20)
        os.makedirs(self.old)
        with open(os.path.join(self.old, "blob.bin"), "wb") as f:
            f.write(data)
        self.migration.migrate_from_burst()
        with open(os.path.join(self.new, "blob.bin"), "rb") as f:
            self.assertEqual(f.read(), data)

    def test_existing_file_in_new_profile_not_overwritten(self):
        self.make_old_profile('<settings version="2"></settings>')
        self.write(self.new, "overrides.json", "mine")
        self.assertTrue(self.migration.migrate_from_burst())
        self.assertEqual(self.read(self.new, "overrides.json"), "mine")
        self.assertEqual(self.read(self.new, "providers/custom.json"), '{"x": 1}')

    def test_overrides_path_default_rewritten_other_kept(self):
        self.make_old_profile('<settings version="2"><setting id="overrides_path">%s</setting>'
                              '</settings>' % OLD_URL)
        self.assertTrue(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [("overrides_path", NEW_URL)])

        shutil.rmtree(self.root); self.set_calls[:] = []
        self.make_old_profile('<settings version="2"><setting id="overrides_path">/my/dir/</setting>'
                              '</settings>')
        self.assertTrue(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [("overrides_path", "/my/dir/")])

    def test_second_call_does_nothing(self):
        self.make_old_profile('<settings version="2"><setting id="a">1</setting></settings>')
        self.assertTrue(self.migration.migrate_from_burst())
        self.set_calls[:] = []
        os.remove(os.path.join(self.new, "overrides.json"))
        self.assertFalse(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [])
        self.assertFalse(os.path.exists(os.path.join(self.new, "overrides.json")))

    def test_no_old_profile_writes_marker_only(self):
        self.assertFalse(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [])
        self.assertTrue(self.marker())
        self.assertEqual(sorted(self.snapshot(self.new)), [MARKER])

    def test_malformed_settings_logged_no_raise_no_marker(self):
        self.make_old_profile("<settings><setting id=")
        self.assertFalse(self.migration.migrate_from_burst())
        self.assertEqual(self.set_calls, [])
        self.assertFalse(self.marker())
        self.assertTrue(self.logs)

    def test_copy_error_logged_no_raise_no_marker(self):
        self.make_old_profile('<settings version="2"><setting id="a">1</setting></settings>')
        with mock.patch("shutil.copy2", side_effect=OSError("disk full")):
            self.assertFalse(self.migration.migrate_from_burst())
        self.assertFalse(self.marker())
        self.assertTrue(any("disk full" in m for m in self.logs))

    def test_interrupted_copy_is_completed_on_retry(self):
        self.make_old_profile('<settings version="2"></settings>')
        real_copy = shutil.copy2

        def partial_copy(src, dst):
            with open(dst, "w") as f:
                f.write("{")  # truncated write, then the copy dies
            raise OSError("killed mid-copy")

        with mock.patch("shutil.copy2", side_effect=partial_copy):
            self.assertFalse(self.migration.migrate_from_burst())
        with mock.patch("shutil.copy2", side_effect=real_copy):
            self.assertTrue(self.migration.migrate_from_burst())
        self.assertEqual(self.read(self.new, "overrides.json"), '{"o": 2}')
        self.assertEqual(self.read(self.new, "providers/custom.json"), '{"x": 1}')
        self.assertTrue(self.marker())



class EntryPointOrder(unittest.TestCase):
    def test_migration_runs_before_settings_reading_imports(self):
        # burst.client reads settings at import time (L4), so the migration
        # call must precede every burst.* import except burst.migration.
        with open(os.path.join(REPO, "burst.py"), encoding="utf-8") as f:
            lines = [l.strip() for l in f]
        call = lines.index("migrate_from_burst()")
        burst_imports = [i for i, l in enumerate(lines)
                         if l.startswith("from burst.") and not l.startswith("from burst.migration")]
        self.assertTrue(burst_imports)
        self.assertLess(call, min(burst_imports))


if __name__ == "__main__":
    unittest.main()
