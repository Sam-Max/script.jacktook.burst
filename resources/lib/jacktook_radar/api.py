# -*- coding: utf-8 -*-
"""Public search API of Jacktook Radar (``script.jacktook.radar``).

Any Kodi addon can use Radar as a search provider::

    <import addon="script.jacktook.radar" version="0.1.0"/>

    from jacktook_radar import api
    results = api.search_movie("tt0133093", "The Matrix", year=1999, silent=True)

Every search returns a list of dicts with the keys ``name``, ``uri``,
``info_hash``, ``size`` (bytes, int), ``size_label``, ``seeds``, ``peers``,
``provider``, ``language`` and ``resolution``. Searches never raise: tracker and
network errors are logged and the search returns what it found (or ``[]``).
Radar always reads its own settings, never the calling addon's.
"""

import importlib.util
import logging
import math
import os
import sys
import threading
from time import monotonic

API_VERSION = "1"

log = logging.getLogger(__name__)

# <addon root>/resources/lib/jacktook_radar/api.py
_ADDON_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_SITE_PACKAGES = os.path.join(_ADDON_ROOT, "resources", "site-packages")

RESOLUTION_LABELS = {
    "filter_240p": "SD",
    "filter_480p": "SD",
    "filter_720p": "720p",
    "filter_1080p": "1080p",
    "filter_2k": "1440p",
    "filter_4k": "4K",
}
UNKNOWN_RESOLUTION = "unknown"


def _add_paths():
    """Kodi only puts resources/lib on sys.path; add Radar's bundled dependencies."""
    if _SITE_PACKAGES not in (os.path.abspath(p) for p in sys.path if p):
        sys.path.insert(0, _SITE_PACKAGES)


_add_paths()

_engine = None
_engine_lock = threading.Lock()


class _Expired(Exception):
    """The caller's deadline passed before Radar could start the search."""
_ENGINE_PACKAGE = __package__ + "._engine"


def _load_engine(deadline=None):
    """Load Radar's engine without using a caller's top-level ``radar_engine`` or ``burst`` package."""
    global _engine
    if deadline is None:
        _engine_lock.acquire()
    elif not _engine_lock.acquire(timeout=min(threading.TIMEOUT_MAX, max(0, deadline - monotonic()))):
        raise _Expired
    try:
        if deadline is not None and monotonic() >= deadline:
            raise _Expired
        if _engine is None:
            if _ENGINE_PACKAGE not in sys.modules:
                path = os.path.join(_ADDON_ROOT, "radar_engine", "__init__.py")
                spec = importlib.util.spec_from_file_location(_ENGINE_PACKAGE, path)
                package = importlib.util.module_from_spec(spec)
                sys.modules[_ENGINE_PACKAGE] = package
                try:
                    spec.loader.exec_module(package)
                except BaseException:
                    del sys.modules[_ENGINE_PACKAGE]
                    raise

            from ._engine import search as engine
            _engine = engine
        return _engine
    finally:
        _engine_lock.release()


# Payloads

def _payload(**kwargs):
    payload = {"silent": False, "skip_auth": False}
    payload.update(kwargs)
    return payload


def _titles(title, titles):
    """Titles dict with lower-case language keys, ``source``/``original`` by default."""
    if isinstance(titles, dict) and titles:
        return dict((k.lower(), v) for k, v in titles.items())
    return {"source": title, "original": title}


def _year(year):
    """Public API year: optional, the engine formats a missing one as an empty string."""
    return "" if year is None else year


def _general_payload(query, silent=False):
    return _payload(query=query, silent=silent)


def _movie_payload(imdb_id, title, titles, year, silent=False):
    return _payload(imdb_id=imdb_id, title=title, titles=_titles(title, titles),
                    year=year, silent=silent)


def _season_payload(imdb_id, title, season, titles, year, silent=False):
    return _payload(imdb_id=imdb_id, title=title, titles=_titles(title, titles),
                    season=season, year=year, silent=silent)


def _episode_payload(imdb_id, title, season, episode, titles, year, silent=False, anime=False):
    payload = _payload(imdb_id=imdb_id, title=title, titles=_titles(title, titles),
                       season=season, episode=episode, year=year, silent=silent)
    if anime:
        payload["anime"] = True
    return payload


def _raw_search(payload, method):
    """Run one search through the engine and return the engine's own result dicts.

    Searches in one process run one at a time (``radar_engine.search.search`` holds a lock).
    """
    return _load_engine(payload.get('_deadline')).search(payload, method)


# Results

def _resolution(filtering, name):
    """Human resolution label from the filtering resolution rules."""
    key = filtering.determine_resolution(name)[0]
    # determine_resolution() falls back to 480p when nothing matches
    if not filtering.included_rx(name, keys=filtering.resolutions.get(key)):
        return UNKNOWN_RESOLUTION
    return RESOLUTION_LABELS.get(key, UNKNOWN_RESOLUTION)


def _size_bytes(label):
    from ._engine.utils import size_int
    if not label:
        return 0
    try:
        return int(size_int(label))
    except Exception:
        return 0


def _to_results(items):
    if not items:
        return []
    from ._engine.filtering import Filtering
    filtering = Filtering()
    results = []
    for item in items:
        name = item.get("name") or ""
        label = item.get("size") or ""
        results.append({
            "name": name,
            "uri": item.get("uri") or "",
            "info_hash": item.get("info_hash") or "",
            "size": _size_bytes(label),
            "size_label": label,
            "seeds": item.get("seeds") or 0,
            "peers": item.get("peers") or 0,
            "provider": item.get("provider") or "",
            "language": item.get("language") or "",
            "resolution": _resolution(filtering, name),
        })
    return results


def _search(payload, method, deadline=None):
    try:
        if deadline is not None:
            if not math.isfinite(deadline) or deadline <= monotonic():
                return []
            payload['_deadline'] = deadline
        return _to_results(_raw_search(payload, method))
    except Exception as e:
        if deadline is None or not isinstance(e, _Expired):
            log.error("Radar %s search failed: %r", method, e, exc_info=True)
        return []


# Public API

def search(query, silent=False, *, deadline=None):
    """Free-text search on the providers enabled for all content."""
    return _search(_general_payload(query, silent), "general", deadline)


def search_movie(imdb_id, title, year=None, titles=None, silent=False, *, deadline=None):
    """Movie search. ``titles`` maps language codes to translated titles."""
    return _search(_movie_payload(imdb_id, title, titles, _year(year), silent), "movie", deadline)


def search_season(imdb_id, title, season, year=None, titles=None, silent=False, *, deadline=None):
    """Whole-season search of a show."""
    return _search(_season_payload(imdb_id, title, season, titles, _year(year), silent), "season", deadline)


def search_episode(imdb_id, title, season, episode, year=None, titles=None,
                   anime=False, silent=False, *, deadline=None):
    """Episode search; ``anime=True`` uses the providers' anime queries."""
    return _search(_episode_payload(imdb_id, title, season, episode, titles, _year(year), silent, anime),
                   "episode", deadline)


def enabled_providers(kind="movie"):
    """Display names of the providers enabled for ``kind``
    (``general``, ``movie``, ``season``, ``episode`` or ``anime``)."""
    try:
        _load_engine()
        from ._engine.utils import get_enabled_providers
        from ._engine.providers.definitions import definitions
        return [definitions[p]["name"] for p in get_enabled_providers(kind)]
    except Exception as e:
        log.error("Radar enabled_providers(%r) failed: %r", kind, e, exc_info=True)
        return []
