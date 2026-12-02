"""Run the Kodi entry point with stubbed dependencies and separate profiles."""

import runpy
import sys
from pathlib import Path
from types import ModuleType

ENTRY = Path(__file__).resolve().parents[1] / "radar.py"


def test_startup_leaves_legacy_profile_alone(tmp_path, monkeypatch, capsys):
    profiles = tmp_path / "addon_data"
    old = profiles / "script.jacktook.burst"
    radar = profiles / "script.jacktook.radar"
    old.mkdir(parents=True)
    radar.mkdir()
    legacy_files = {
        "settings.xml": '<settings><setting id="timeout">10</setting></settings>',
        "overrides.json": '{"legacy": true}',
    }
    radar_files = {"settings.xml": '<settings><setting id="max_results">5</setting></settings>'}
    for profile, files in ((old, legacy_files), (radar, radar_files)):
        for name, content in files.items():
            (profile / name).write_text(content, encoding="utf-8")

    accesses, setting_writes = [], []

    def translate(path):
        if old.name in path:
            accesses.append(path)
        return str(tmp_path / path.removeprefix("special://profile/"))

    opened = []

    class Addon:
        def __init__(self, id=None):
            if id == old.name:
                accesses.append(id)

        def getAddonInfo(self, key):
            return {"profile": f"special://profile/addon_data/{radar.name}/"}[key]

        def setSetting(self, key, value):
            setting_writes.append((key, value))

        def openSettings(self):
            opened.append(True)

    def stub(name, **attrs):
        module = ModuleType(name)
        vars(module).update(attrs)
        monkeypatch.setitem(sys.modules, name, module)

    stub("xbmc", log=lambda *args: None, translatePath=translate)
    stub("xbmcaddon", Addon=Addon)
    stub("xbmcvfs", translatePath=translate)
    monkeypatch.syspath_prepend(str(ENTRY.parent))
    monkeypatch.setattr(sys, "argv", [str(ENTRY)])

    runpy.run_path(str(ENTRY), run_name="__main__")

    assert capsys.readouterr() == ("", "")
    assert accesses == [], "startup looked up the legacy profile"
    assert setting_writes == []
    assert opened == [True], "launching Radar without an action opens its settings"
    for profile, files in ((old, legacy_files), (radar, radar_files)):
        assert {file.name: file.read_text(encoding="utf-8") for file in profile.iterdir()} == files
