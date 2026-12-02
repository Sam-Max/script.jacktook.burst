# -*- coding: utf-8 -*-
"""Kodi script entry point for Radar maintenance actions.

Jacktook searches through ``jacktook_radar.api``; this script handles
``RunScript(script.jacktook.radar, clear_cookies)`` from the settings dialog and
opens the settings when Radar is launched from Program add-ons.
"""

import logging
import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_ROOT, "resources", "site-packages"))
sys.path.insert(0, os.path.join(_ROOT, "resources", "lib"))


def clear_cookies():
    from radar_engine.client import Client

    client = Client()
    cookies = client._locate_cookies()
    logging.info("Removing cookies from %s" % (cookies))
    if os.path.isfile(cookies):
        os.remove(cookies)
        logging.info("Successfully removed cookies file")


def open_settings():
    import xbmcaddon

    xbmcaddon.Addon("script.jacktook.radar").openSettings()


action = None
if len(sys.argv) >= 2:
    action = sys.argv[1]

if action and "clear_cookies" in action:
    clear_cookies()
elif not action:
    # Kodi runs the script without arguments when it is opened from Program add-ons.
    open_settings()
