import sys
from kodi_six import xbmcaddon
from kodi_six.utils import py2_decode

RADAR_ADDON_ID = "script.jacktook.radar"

PY3 = sys.version_info[0] == 3

if PY3:
    text_type = str
else:
    text_type = unicode

# Explicit id: through the public API this code runs inside the caller's addon,
# where Addon() without an id would be the caller and not Radar.
ADDON = xbmcaddon.Addon(RADAR_ADDON_ID)
ADDON_ID = RADAR_ADDON_ID
ADDON_NAME = ADDON.getAddonInfo("name")
ADDON_ICON = ADDON.getAddonInfo("icon")
ADDON_VERSION = ADDON.getAddonInfo("version")

# Borrowed from xbmcswift2
def get_setting(key, converter=str, choices=None):
    value = ADDON.getSetting(id=key)
    if isinstance(choices, (list, tuple)):
        return choices[int(value)]
    elif converter is text_type or converter is str:
        return py2_decode(value)
    elif converter is bool:
        return value == 'true'
    elif converter is int:
        return int(value)
    else:
        raise TypeError('Acceptable converters are str, unicode, bool and '
                        'int. Acceptable choices are instances of list '
                        ' or tuple.')
    

def set_setting(key, val):
    return ADDON.setSetting(id=key, value=val)