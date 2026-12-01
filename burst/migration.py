# -*- coding: utf-8 -*-
"""One-time migration of the user's configuration from the old addon id
``script.jacktook.burst`` to ``script.jacktook.radar``.

Must run before any ``burst.*`` module that reads settings is imported, so it
only depends on the standard library and the Kodi modules.
"""

import os
import shutil
from xml.etree import ElementTree

import xbmc
import xbmcaddon
import xbmcvfs

ADDON_ID = "script.jacktook.radar"
OLD_PROFILE = "special://profile/addon_data/script.jacktook.burst/"
NEW_PROFILE = "special://profile/addon_data/script.jacktook.radar/"
MARKER = ".migrated_from_burst"
SETTINGS = "settings.xml"


def _log(msg, level_name="LOGINFO", default_level=1):
    xbmc.log("[script.jacktook.radar] migration: %s" % msg, getattr(xbmc, level_name, default_level))


def _translate(path):
    translate = getattr(xbmcvfs, "translatePath", None) or xbmc.translatePath
    return translate(path)


def _read_settings(path):
    """Return [(id, value)] of non-default settings from a settings.xml
    (v2 ``<setting id="x">v</setting>`` or legacy ``<setting id="x" value="v"/>``)."""
    if not os.path.isfile(path):
        return []
    root = ElementTree.parse(path).getroot()
    values = []
    for node in root.iter("setting"):
        setting_id = node.get("id")
        if not setting_id or node.get("default") == "true":
            continue
        value = node.get("value") if "value" in node.attrib else (node.text or "")
        values.append((setting_id, value))
    return values


def _copy_missing(src, dst):
    """Copy every file under src into dst (except the top-level settings.xml and
    marker), never overwriting an existing destination file."""
    def _raise(error):
        raise error

    for dirpath, _dirs, files in os.walk(src, onerror=_raise):
        rel = os.path.relpath(dirpath, src)
        target_dir = dst if rel == "." else os.path.join(dst, rel)
        if not os.path.isdir(target_dir):
            os.makedirs(target_dir)
        for name in files:
            if rel == "." and name in (SETTINGS, MARKER):
                continue
            target = os.path.join(target_dir, name)
            if os.path.exists(target):
                continue
            # Copy beside the target and rename atomically: an interrupted copy
            # never leaves a truncated file under the final name.
            partial = target + ".migrating"
            shutil.copy2(os.path.join(dirpath, name), partial)
            os.replace(partial, target)


def migrate_from_burst():
    """Migrate the old profile once. Returns True when something was migrated.

    Never raises: failures are logged and no marker is written so it retries."""
    try:
        # Explicit id: through the public API this runs inside the caller's addon.
        addon = xbmcaddon.Addon(ADDON_ID)
        new_profile = _translate(addon.getAddonInfo("profile") or NEW_PROFILE)
        marker = os.path.join(new_profile, MARKER)
        if os.path.exists(marker):
            return False

        old_profile = _translate(OLD_PROFILE)
        migrated = False
        if os.path.isdir(old_profile) and \
                os.path.realpath(old_profile) != os.path.realpath(new_profile):
            old_settings = _read_settings(os.path.join(old_profile, SETTINGS))
            # Settings the user already customised in Radar win over old ones.
            existing = set(i for i, _v in _read_settings(os.path.join(new_profile, SETTINGS)))
            _copy_missing(old_profile, new_profile)
            for setting_id, value in old_settings:
                if setting_id in existing:
                    continue
                if setting_id == "overrides_path" and \
                        value.rstrip("/") in (OLD_PROFILE.rstrip("/"), old_profile.rstrip("/")):
                    value = NEW_PROFILE
                addon.setSetting(setting_id, value)
            migrated = True
            _log("configuration copied from %s" % OLD_PROFILE)

        if not os.path.isdir(new_profile):
            os.makedirs(new_profile)
        with open(marker, "w") as f:
            f.write("1")
        return migrated
    except Exception as e:
        _log("failed, will retry on next run: %r" % e, "LOGERROR", 4)
        return False
