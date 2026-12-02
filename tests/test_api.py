# -*- coding: utf-8 -*-
"""Tests for the public search API ``jacktook_radar.api`` (S3).

Kodi is stubbed and Jacktook is not needed. No request leaves the machine:
provider execution (``radar_engine.search.process``) is replaced by a fake and socket
connections fail loudly. The caller's own ``Addon()`` is a different addon with
different settings, so every test also proves Radar reads its own settings.
"""
import copy, importlib, importlib.util, os, shutil, socket, subprocess, sys, tempfile, textwrap
import threading, types, unittest
from pathlib import Path
from time import monotonic
from unittest import mock
from xml.etree import ElementTree

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(REPO, "resources", "lib")
SITE = os.path.join(REPO, "resources", "site-packages")
RADAR_ID = "script.jacktook.radar"
PREFIXES = ("xbmc", "xbmcaddon", "xbmcgui", "xbmcvfs", "kodi_six", "burst", "radar_engine", "jacktook_radar",
            "overrides", "antizapret")
ENGINE = "jacktook_radar._engine"

BASE = {"timeout": "5", "max_retries": "1", "max_results": "10", "sort_by": "3", "proxy_type": "5",
        "proxy_use_type": "2", "proxy_port": "1080", "min_size": "0", "max_size": "100",
        "overwrite_anime_original_title": "1", "min_size_movies": "0", "max_size_movies": "100",
        "min_size_seasons": "0", "max_size_seasons": "100", "min_size_episodes": "0",
        "max_size_episodes": "100"}
# Radar: YTS for everything, Knaben only for shows.
RADAR_SETTINGS = dict(BASE, use_yts="true", yts_contains="0", use_knaben="true", knaben_contains="2")
# The calling addon: different providers, so reading its settings is visible.
CALLER_SETTINGS = dict(BASE, use_eztv="true", eztv_contains="0")

STATE = {}


class Addon:
    ids = []

    def __init__(self, id=None):
        Addon.ids.append(id)
        self.radar = id == RADAR_ID
        self.settings = RADAR_SETTINGS if self.radar else CALLER_SETTINGS

    def getAddonInfo(self, key):
        if self.radar:
            info = {"id": RADAR_ID, "name": "Jacktook Radar", "path": REPO, "icon": "icon.png",
                    "profile": STATE["radar_profile"], "version": "0.0.101"}
        else:
            info = {"id": "plugin.video.caller", "name": "Caller", "path": STATE["caller_path"],
                    "icon": "caller.png", "profile": STATE["caller_profile"], "version": "1.0.0"}
        return info.get(key, "")

    def getSetting(self, id=None): return self.settings.get(id, "")
    def setSetting(self, id=None, value=None): return None
    def openSettings(self): return None
    def getLocalizedString(self, id): return "%s"


class Dialog:
    notifications = []
    def notification(self, *a, **k): Dialog.notifications.append(a)
    def ok(self, *a, **k): return True


class DialogProgressBG:
    created = []
    def create(self, *a, **k): DialogProgressBG.created.append(a)
    def update(self, *a, **k): return None
    def close(self): return None
    def iscanceled(self): return False


def _mod(name, **attrs):
    m = types.ModuleType(name); m.__dict__.update(attrs); sys.modules[name] = m; return m


def _ours(name):
    return any(name == p or name.startswith(p + ".") for p in PREFIXES)


def setUpModule():
    STATE["root"] = tempfile.mkdtemp()
    for d in ("radar_profile", "caller_profile", "caller_path"):
        STATE[d] = os.path.join(STATE["root"], d)
        os.makedirs(STATE[d])
    STATE["modules"] = {k: v for k, v in sys.modules.items() if _ours(k)}
    STATE["path"] = list(sys.path)
    for k in list(STATE["modules"]):
        sys.modules.pop(k, None)

    def py(s): return s.decode("utf-8") if isinstance(s, bytes) else s
    _mod("kodi_six")
    _mod("kodi_six.xbmcaddon", Addon=Addon)
    _mod("kodi_six.xbmc", ISO_639_1="ISO_639_1", LOGERROR=4, LOGINFO=1, getInfoLabel=lambda n: "20.2",
         getLanguage=lambda fmt=None: "en", log=lambda *a, **k: None, translatePath=lambda p: p)
    _mod("kodi_six.xbmcgui", Dialog=Dialog, DialogProgressBG=DialogProgressBG)
    _mod("kodi_six.xbmcvfs", translatePath=lambda p: STATE["root"] if p == "special://temp" else p)
    _mod("kodi_six.utils", py2_decode=py, py2_encode=py)
    for n in ("xbmc", "xbmcaddon", "xbmcgui", "xbmcvfs"):
        sys.modules[n] = sys.modules["kodi_six." + n]
    if LIB not in sys.path:
        sys.path.insert(0, LIB)


def tearDownModule():
    for k in [k for k in sys.modules if _ours(k)]:
        sys.modules.pop(k, None)
    sys.modules.update(STATE["modules"])
    sys.path[:] = STATE["path"]
    shutil.rmtree(STATE["root"], ignore_errors=True)


def api():
    return importlib.import_module("jacktook_radar.api")


def engine():
    api().enabled_providers()  # loads the engine the way a caller does
    return sys.modules[ENGINE + ".search"]


def raw(name="Movie.2020.1080p.BluRay.x264", size="1.5 GB", seeds=10, peers=3, provider="YTS",
        info_hash="ABCDEF0123456789ABCDEF0123456789ABCDEF01"):
    """A result as radar_engine.provider.generate_payload builds it."""
    return {"name": name, "uri": "magnet:?xt=urn:btih:%s&dn=x" % info_hash, "info_hash": info_hash,
            "size": size, "seeds": seeds, "peers": peers, "language": "en", "provider": provider,
            "icon": "/x/yts.png", "sort_resolution": 4, "sort_balance": 99}


def _no_network(*a, **k):
    raise AssertionError("network access attempted in tests")


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        Dialog.notifications[:] = []
        DialogProgressBG.created[:] = []
        patches = [mock.patch.object(socket.socket, "connect", _no_network),
                   mock.patch.object(socket, "create_connection", _no_network)]
        for p in patches:
            p.start(); self.addCleanup(p.stop)

    def fake_process(self, results=None, error=None, side=None):
        def process(**kw):
            if side:
                side(kw)
            if error:
                raise error
            return [dict(r) for r in (results if results is not None else [raw()])]
        p = mock.patch.object(engine(), "process", side_effect=process)
        p.start(); self.addCleanup(p.stop)

    def spy_search(self):
        calls = []
        def recorder(payload, method="general"):
            calls.append((copy.deepcopy(payload), method))
            return []
        p = mock.patch.object(engine(), "search", side_effect=recorder)
        p.start(); self.addCleanup(p.stop)
        return calls


class PayloadMapping(ApiTestCase):
    def test_api_version(self):
        self.assertEqual(api().API_VERSION, "1")

    def test_search_general(self):
        calls = self.spy_search()
        self.assertEqual(api().search("matrix", silent=True), [])
        self.assertEqual(calls, [({"query": "matrix", "silent": True, "skip_auth": False}, "general")])

    def test_search_movie_default_titles_and_year(self):
        calls = self.spy_search()
        api().search_movie("tt0133093", "The Matrix")
        self.assertEqual(calls, [({"imdb_id": "tt0133093", "title": "The Matrix",
                                   "titles": {"source": "The Matrix", "original": "The Matrix"},
                                   "year": "", "silent": False, "skip_auth": False}, "movie")])

    def test_search_movie_titles_lower_cased_and_year(self):
        calls = self.spy_search()
        api().search_movie("tt1", "T", year=1999, titles={"EN": "E", "Source": "S"}, silent=True)
        payload, method = calls[0]
        self.assertEqual(method, "movie")
        self.assertEqual(payload["titles"], {"en": "E", "source": "S"})
        self.assertEqual(payload["year"], 1999)
        self.assertTrue(payload["silent"])

    def test_search_season(self):
        calls = self.spy_search()
        api().search_season("tt2", "Show", 3, year=2011)
        self.assertEqual(calls, [({"imdb_id": "tt2", "title": "Show",
                                   "titles": {"source": "Show", "original": "Show"},
                                   "season": 3, "year": 2011, "silent": False, "skip_auth": False},
                                  "season")])

    def test_search_episode(self):
        calls = self.spy_search()
        api().search_episode("tt3", "Show", 1, 2)
        payload, method = calls[0]
        self.assertEqual(method, "episode")
        self.assertEqual((payload["season"], payload["episode"]), (1, 2))
        self.assertFalse(payload.get("anime", False))
        self.assertEqual(payload["titles"], {"source": "Show", "original": "Show"})

    def test_search_episode_anime(self):
        calls = self.spy_search()
        api().search_episode("tt4", "Naruto", 1, 5, titles={"JP": "Naruto"}, anime=True, silent=True)
        payload, method = calls[0]
        self.assertEqual(method, "episode")
        self.assertIs(payload["anime"], True)
        self.assertEqual(payload["titles"], {"jp": "Naruto"})

    def test_anime_reaches_engine_as_anime_method(self):
        self.fake_process([raw()])
        with mock.patch.object(engine(), "run_provider", wraps=engine().run_provider) as run:
            api().search_episode("tt4", "Naruto", 1, 5, anime=True, silent=True)
        self.assertEqual({c.args[2] for c in run.call_args_list}, {"anime"})


    def test_deadline_is_forwarded_by_all_search_methods(self):
        calls = self.spy_search()
        search = api()
        deadline = monotonic() + 10
        for method, args, expected in (
            (search.search, ('Title',), 'general'),
            (search.search_movie, ('tt1', 'Title'), 'movie'),
            (search.search_season, ('tt1', 'Title', 1), 'season'),
            (search.search_episode, ('tt1', 'Title', 1, 2), 'episode'),
        ):
            with self.subTest(method=expected):
                self.assertEqual(method(*args, deadline=deadline), [])
                self.assertEqual(calls[-1][1], expected)
                self.assertEqual(calls[-1][0]['_deadline'], deadline)
        self.assertEqual(len(calls), 4)


class ResultMapping(ApiTestCase):
    KEYS = {"name", "uri", "info_hash", "size", "size_label", "seeds", "peers", "provider",
            "language", "resolution"}

    def test_result_format(self):
        self.fake_process([raw()])
        results = api().search_movie("tt1", "Movie", silent=True)
        self.assertEqual(results, [{
            "name": "Movie.2020.1080p.BluRay.x264",
            "uri": "magnet:?xt=urn:btih:ABCDEF0123456789ABCDEF0123456789ABCDEF01&dn=x",
            "info_hash": "ABCDEF0123456789ABCDEF0123456789ABCDEF01",
            "size": 1500000000, "size_label": "1.5 GB", "seeds": 10, "peers": 3,
            "provider": "YTS", "language": "en", "resolution": "1080p"}])
        self.assertIsInstance(results[0]["size"], int)

    def test_no_internal_keys(self):
        self.fake_process([raw()])
        for item in api().search("movie", silent=True):
            self.assertEqual(set(item), self.KEYS)

    def test_resolution_labels_and_unknown_size(self):
        names = {"A.2160p.WEB": "4K", "B.720p.HDTV": "720p", "C.DVDRip.XviD": "SD",
                 "D.1440p": "1440p", "E no tags": "unknown"}
        results = [raw(name=n, size="", seeds=20 - i, info_hash="%040d" % i)
                   for i, n in enumerate(names)]
        self.fake_process(results)
        got = {r["name"]: r for r in api().search("x", silent=True)}
        self.assertEqual({n: got[n]["resolution"] for n in names}, names)
        self.assertEqual({r["size"] for r in got.values()}, {0})
        self.assertEqual({r["size_label"] for r in got.values()}, {""})


class Behaviour(ApiTestCase):
    def test_silent_suppresses_every_dialog(self):
        def failing(kw):
            kw["report_error"]("tracker down")
        self.fake_process([raw()], side=failing)
        self.assertTrue(api().search_movie("tt1", "Movie", silent=True))
        self.assertEqual(DialogProgressBG.created, [])
        self.assertEqual(Dialog.notifications, [])

    def test_not_silent_keeps_dialogs(self):
        def failing(kw):
            kw["report_error"]("tracker down")
        self.fake_process([raw()], side=failing)
        api().search_movie("tt1", "Movie")
        self.assertTrue(DialogProgressBG.created)
        self.assertTrue(any("tracker down" in a[1] for a in Dialog.notifications))

    def test_no_enabled_providers_returns_empty(self):
        self.fake_process([raw()])
        with mock.patch.dict(RADAR_SETTINGS, {"use_yts": "false", "use_knaben": "false"}):
            self.assertEqual(api().search_movie("tt1", "Movie", silent=True), [])
            self.assertEqual(api().enabled_providers("movie"), [])
        self.assertEqual(Dialog.notifications, [])

    def test_raising_provider_is_logged_not_raised(self):
        self.fake_process(error=ConnectionError("tracker unreachable"))
        with self.assertLogs(level="ERROR") as logs:
            self.assertEqual(api().search_movie("tt1", "Movie", silent=True), [])
        self.assertTrue(any("tracker unreachable" in line for line in logs.output))

    def test_cookie_sync_rejection_is_logged_even_in_silent_search(self):
        engine()
        provider = sys.modules[ENGINE + ".provider"]
        client = mock.Mock(content="Invalid", use_cookie_sync=False,
                           cookie_exists=mock.Mock(return_value=True))
        with mock.patch.dict(RADAR_SETTINGS, {"use_yts": "false", "use_torrentleech": "true",
                                             "torrentleech_contains": "0"}), \
             mock.patch.object(provider, "Client", return_value=client), \
             mock.patch.object(provider, "generate_payload", return_value=[]):
            with self.assertLogs(provider.__name__, level="ERROR") as logs:
                self.assertEqual(api().search_movie("tt1", "Movie", silent=True), [])
            message = f"ERROR:{provider.__name__}:[torrentleech] > Could not authorize provider using cookie sync"
            self.assertEqual(logs.output, [message] * client.open.call_count)
            self.assertEqual(client.status, 403)
            self.assertEqual(DialogProgressBG.created, [])
            self.assertEqual(Dialog.notifications, [])

            client.open.reset_mock()
            with self.assertLogs(provider.__name__, level="ERROR") as visible_logs:
                self.assertEqual(api().search_movie("tt1", "Movie"), [])
            self.assertEqual(visible_logs.output, [message] * client.open.call_count)
            self.assertTrue(DialogProgressBG.created)
            self.assertEqual([a[1] for a in Dialog.notifications], ["TorrentLeech"])

    def test_engine_network_error_is_logged_not_raised(self):
        self.fake_process([raw()])
        with mock.patch.object(engine(), "cookie_sync", side_effect=OSError("github down")):
            with self.assertLogs(level="ERROR") as logs:
                for call in (lambda: api().search("x", silent=True),
                             lambda: api().search_movie("tt1", "M", silent=True),
                             lambda: api().search_season("tt1", "M", 1, silent=True),
                             lambda: api().search_episode("tt1", "M", 1, 1, silent=True)):
                    self.assertEqual(call(), [])
        self.assertTrue(any("github down" in line for line in logs.output))

    def test_settings_are_radars_not_callers(self):
        self.assertEqual(api().enabled_providers("movie"), ["YTS"])
        self.assertEqual(api().enabled_providers(), ["YTS"])
        self.assertEqual(sorted(api().enabled_providers("season")), ["Knaben", "YTS"])
        self.assertEqual(sorted(api().enabled_providers("episode")), ["Knaben", "YTS"])
        self.assertEqual(api().enabled_providers("general"), ["YTS"])
        self.assertNotIn(None, Addon.ids)  # never the caller's Addon()
        self.assertIn(RADAR_ID, Addon.ids)
        for name in (ENGINE + ".kodi", ENGINE + ".utils", ENGINE + ".providers.definitions", "antizapret"):
            self.assertTrue(sys.modules[name].ADDON.radar, name)

    def test_deadline_closes_progress_and_releases_lock_while_provider_is_still_running(self):
        started, release, finished = (threading.Event() for _ in range(3))

        def process(filtering, **kwargs):
            if filtering.info['title'] == 'Slow':
                started.set()
                try:
                    release.wait(3)
                    return [raw(name='Stale.1080p', info_hash='1' * 40)]
                finally:
                    finished.set()
            return [raw(name='Current.1080p', info_hash='2' * 40)]

        radar = engine()
        with mock.patch.object(radar, 'process', process), mock.patch.object(
            DialogProgressBG, 'close', autospec=True
        ) as close:
            try:
                self.assertEqual(api().search_movie('tt1', 'Slow', deadline=monotonic() + 0.3), [])
                self.assertTrue(started.is_set())
                self.assertFalse(finished.is_set())
                self.assertEqual(len(DialogProgressBG.created), 1)
                close.assert_called_once()
                second = api().search_movie('tt1', 'Current', silent=True, deadline=monotonic() + 1)
                self.assertEqual([row['name'] for row in second], ['Current.1080p'])
                self.assertFalse(finished.is_set())
                close.assert_called_once()
            finally:
                release.set()
                if started.is_set():
                    self.assertTrue(finished.wait(1))

    def test_deadline_keeps_on_time_results_and_drops_late_publication(self):
        radar, release, done = engine(), threading.Event(), threading.Event()

        def process(provider, filtering, report_error, **kwargs):
            if filtering.info['title'] == 'First' and provider == 'knaben':
                release.wait(3)
                report_error('late error')
                done.set()
                return [raw(name='Stale.1080p', info_hash='1' * 40)]
            if filtering.info['title'] == 'Second':
                release.set()
                self.assertTrue(done.wait(2))
            return [raw(name=filtering.info['title'] + '.1080p', info_hash='2' * 40)]

        with mock.patch.object(radar, 'process', process), \
             mock.patch.object(radar, 'get_enabled_providers', lambda method: ['yts', 'knaben']):
            try:
                first = api().search_movie('tt1', 'First', silent=True, deadline=monotonic() + 0.4)
                self.assertEqual([row['name'] for row in first], ['First.1080p'])
                self.assertFalse(radar.search_lock.locked())
                second = api().search_movie('tt1', 'Second', silent=True, deadline=monotonic() + 2)
                self.assertEqual([row['name'] for row in second], ['Second.1080p'])
                self.assertNotIn('late error', radar.get_errors())
            finally:
                release.set()

    def test_http_timeout_during_cookie_sync_is_not_mistaken_for_the_deadline(self):
        radar = engine()
        self.fake_process([raw(name='Kept.Movie.2020.1080p')])

        def get(*args, **kwargs):
            raise TimeoutError('read timed out')

        with mock.patch.multiple(radar, cookie_sync_enabled=True, cookie_sync_token='synthetic',
                                 cookie_sync_gist_id='', hasCrypto=True), \
             mock.patch.object(radar.requests, 'get', get), \
             mock.patch.object(radar, 'set_setting_if_changed') as write:
            results = api().search_movie('tt1', 'Movie', silent=True, deadline=monotonic() + 2)
        self.assertEqual([row['name'] for row in results], ['Kept.Movie.2020.1080p'])
        write.assert_not_called()

    def test_deadline_bounds_waiting_for_the_engine_lock(self):
        radar = engine()
        result = []
        failures = []

        def search():
            try:
                result.append(api().search_movie('tt1', 'Queued', deadline=monotonic() + 0.1))
            except Exception as error:
                failures.append(type(error).__name__)

        worker = threading.Thread(target=search)
        try:
            with radar.search_lock:
                worker.start()
                worker.join(1)
                self.assertFalse(worker.is_alive())
                self.assertEqual((result, failures, DialogProgressBG.created), ([[]], [], []))
        finally:
            worker.join(2)

    def test_deadline_closes_cookie_dialog_without_waiting_for_network(self):
        radar = engine()
        started, release, finished = (threading.Event() for _ in range(3))

        def get(*args, **kwargs):
            started.set()
            try:
                release.wait(3)
                return types.SimpleNamespace(text='[]')
            finally:
                finished.set()

        with mock.patch.multiple(radar, cookie_sync_enabled=True, cookie_sync_token='synthetic',
                                 cookie_sync_gist_id='', hasCrypto=True), \
             mock.patch.object(radar.requests, 'get', get), \
             mock.patch.object(radar, 'set_setting_if_changed') as write, \
             mock.patch.object(DialogProgressBG, 'close', autospec=True) as close:
            try:
                self.assertEqual(api().search_movie('tt1', 'Slow', deadline=monotonic() + 0.3), [])
                self.assertTrue(started.is_set())
                self.assertFalse(finished.is_set())
                self.assertEqual(len(DialogProgressBG.created), 1)
                close.assert_called_once()
                write.assert_not_called()
                self.assertTrue(radar.search_lock.acquire(blocking=False))
                radar.search_lock.release()
            finally:
                release.set()
                if started.is_set():
                    self.assertTrue(finished.wait(1))
            write.assert_not_called()

    def test_lock_serializes_concurrent_searches(self):
        guard = threading.Lock()
        state = {"active": 0, "max": 0, "entered": 0}
        second = threading.Event()

        def side(kw):
            with guard:
                state["active"] += 1
                state["entered"] += 1
                state["max"] = max(state["max"], state["active"])
                first = state["entered"] == 1
            if first:
                second.wait(1.0)  # without the lock the other search enters meanwhile
            else:
                second.set()
            with guard:
                state["active"] -= 1

        self.fake_process([raw()], side=side)
        out = []
        threads = [threading.Thread(target=lambda: out.append(api().search_movie("tt1", "Movie", silent=True)))
                   for _ in range(2)]
        for t in threads: t.start()
        for t in threads: t.join(20)
        self.assertEqual(state["entered"], 2)
        self.assertEqual(state["max"], 1)
        self.assertEqual([len(r) for r in out], [1, 1])


    def test_timed_out_provider_cannot_publish_into_next_search(self):
        radar = engine()
        add_error = sys.modules[ENGINE + ".utils"].add_error
        expired, second_entered = threading.Event(), threading.Event()
        release_first, release_second = threading.Event(), threading.Event()
        first_finished, second_finished = threading.Event(), threading.Event()
        clock = types.SimpleNamespace(time=lambda: 110 if expired.is_set() else 100)
        run_provider = radar.run_provider
        out = {}

        def process(filtering, report_error=add_error, **kwargs):
            if filtering.info["title"] == "First":
                expired.set()
                if release_first.wait(5):
                    report_error("old provider error")
                    return [raw(name="Stale.1080p", info_hash="1" * 40)]
            else:
                second_entered.set()
                if release_second.wait(5):
                    return [raw(name="Current.1080p", info_hash="2" * 40)]
            return []

        def track_exit(provider, payload, *args):
            try:
                run_provider(provider, payload, *args)
            finally:
                (first_finished if payload["title"] == "First" else second_finished).set()

        def search(title, silent):
            out[title] = api().search_movie("tt1", title, silent=silent)

        first = threading.Thread(target=search, args=("First", True), daemon=True)
        second = threading.Thread(target=search, args=("Second", False), daemon=True)
        with mock.patch.object(radar, "time", clock), \
             mock.patch.object(radar, "process", process), \
             mock.patch.object(radar, "run_provider", track_exit):
            first.start()
            try:
                first.join(5)
                self.assertFalse(first.is_alive(), "first search did not time out")
                self.assertEqual(out["First"], [])
                self.assertFalse(first_finished.is_set())
                second.start()
                self.assertTrue(second_entered.wait(5))
                release_first.set()
                self.assertTrue(first_finished.wait(5))
            finally:
                release_first.set()
                release_second.set()
                first.join(5)
                if second.ident is not None:
                    second.join(5)
                    self.assertTrue(second_finished.wait(5))
            self.assertFalse(second.is_alive())
        self.assertEqual(([r["name"] for r in out["Second"]], Dialog.notifications),
                         (["Current.1080p"], []))


class EngineLoading(ApiTestCase):
    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(sys.modules)
        patch.start()
        self.addCleanup(patch.stop)
        for name in list(sys.modules):
            if name.split(".")[0] in ("burst", "radar_engine", "jacktook_radar"):
                del sys.modules[name]

    def test_caller_owned_engine_package_does_not_shadow_radar(self):
        # A caller may own a top-level package named like Radar's engine, old or new.
        callers = {}
        for top in ("burst", "radar_engine"):
            caller = _mod(top, __path__=[])
            caller.utils = _mod(top + ".utils", get_enabled_providers=mock.Mock(return_value=[]))
            callers[top] = caller
        owned = {n: m for n, m in sys.modules.items() if n.split(".")[0] in callers}
        before = {n: vars(m).copy() for n, m in owned.items()}
        self.assertEqual(api().enabled_providers("movie"), ["YTS"])
        self.assertEqual({n: m for n, m in sys.modules.items() if n.split(".")[0] in callers}, owned)
        for name, attrs in before.items():
            self.assertEqual(vars(sys.modules[name]), attrs)
        for caller in callers.values():
            caller.utils.get_enabled_providers.assert_not_called()

    def test_public_search_without_migration_leaves_legacy_profile_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            legacy_id = "script.jacktook.burst"
            old = Path(tmp, "addon_data", legacy_id)
            profile = old.with_name(RADAR_ID)
            old.mkdir(parents=True)
            profile.mkdir()
            files = {"settings.xml": '<settings><setting id="use_yts">false</setting></settings>',
                     "keep.txt": "original"}
            for name, content in files.items():
                (old / name).write_text(content, encoding="utf-8")
            marker = profile / ".migrated_from_burst"
            self.assertFalse(marker.exists())
            vfs = sys.modules["xbmcvfs"]
            translate = vfs.translatePath
            addon_count = len(Addon.ids)
            with mock.patch.dict(STATE, radar_profile=str(profile)), \
                 mock.patch.object(Addon, "setSetting") as update, \
                 mock.patch.object(vfs, "translatePath", side_effect=lambda p: (
                     str(old) if legacy_id in p else translate(p))) as paths:
                radar = api()
                import requests

                def send(request, **kwargs):
                    response = requests.Response()
                    response.status_code, response.url, response.request = 200, request.url, request
                    response._content = (b'{"data":{"movies":[{"title_long":"Movie (2020)","torrents":['
                                         b'{"quality":"1080p","type":"web","hash":"1234567890123456789012345678901234567890",'
                                         b'"url":"https://example.invalid/movie.torrent","size":"1 GB","seeds":10,"peers":3}]}]}}')
                    return response

                with mock.patch.object(requests.sessions.Session, "send", side_effect=send):
                    results = radar.search_movie("tt1", "Movie", silent=True)

            self.assertEqual({p.name: p.read_text(encoding="utf-8") for p in old.iterdir()}, files)
            self.assertFalse(marker.exists())
            self.assertFalse((profile / "keep.txt").exists())
            self.assertNotIn(legacy_id, Addon.ids[addon_count:])
            self.assertFalse(any(legacy_id in call.args[0] for call in paths.call_args_list))
            update.assert_not_called()
            self.assertEqual([r["provider"] for r in results], ["YTS"])


class Packaging(unittest.TestCase):
    def test_addon_xml_declares_python_module(self):
        root = ElementTree.parse(os.path.join(REPO, "addon.xml")).getroot()
        points = {e.get("point"): e.get("library") for e in root.iter("extension")}
        self.assertEqual(points.get("xbmc.python.module"), "resources/lib")
        self.assertEqual(points.get("xbmc.python.script"), "radar.py")

    def test_api_release_and_documented_minimum_match(self):
        root = ElementTree.parse(os.path.join(REPO, "addon.xml")).getroot()
        minimum = '<import addon="script.jacktook.radar" version="0.1.0"/>'
        readme = Path(REPO, "README.md").read_text(encoding="utf-8")
        self.assertEqual(root.get("version"), "0.1.0")
        self.assertIn(minimum, readme)
        self.assertIn(minimum, api().__doc__)

    def test_import_with_only_resources_lib_on_path(self):
        """A caller only gets resources/lib on sys.path; api finds radar_engine and site-packages itself."""
        code = textwrap.dedent("""
            import sys, types
            sys.path[:] = [p for p in sys.path if p and not p.startswith(%(repo)r)]
            sys.path.insert(0, %(lib)r)
            def mod(name, **attrs):
                m = types.ModuleType(name); m.__dict__.update(attrs); sys.modules[name] = m
            class Addon:
                def __init__(self, id=None): self.id = id
                def getAddonInfo(self, k):
                    return {"id": self.id, "path": %(repo)r if self.id == %(rid)r else "/nonexistent",
                            "profile": %(profile)r, "name": "n", "icon": "i"}.get(k, "")
                def getSetting(self, id=None):
                    return {"use_yts": "true", "yts_contains": "0", "timeout": "5", "max_retries": "1",
                            "max_results": "10", "sort_by": "3", "proxy_type": "5", "proxy_use_type": "2",
                            "proxy_port": "1080", "overwrite_anime_original_title": "1"}.get(id, "")
                def setSetting(self, *a, **k): pass
                def getLocalizedString(self, i): return "%%s"
            mod("kodi_six"); mod("kodi_six.utils", py2_decode=lambda s: s, py2_encode=lambda s: s)
            for n in ("xbmc", "xbmcaddon", "xbmcgui", "xbmcvfs"):
                mod(n, Addon=Addon, log=lambda *a, **k: None, LOGERROR=4, LOGINFO=1, ISO_639_1="",
                    translatePath=lambda p: p, getLanguage=lambda f=None: "en")
                sys.modules["kodi_six." + n] = sys.modules[n]
            from jacktook_radar import api
            import os
            assert os.path.join(%(repo)r, "resources", "site-packages") in sys.path
            assert api.API_VERSION == "1"
            print(api.enabled_providers("movie"))
        """) % {"repo": REPO, "lib": LIB, "rid": RADAR_ID, "profile": STATE["radar_profile"]}
        with tempfile.TemporaryDirectory() as cwd:
            proc = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=cwd,
                                  capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "['YTS']")


class RadarEntryPoint(ApiTestCase):
    """The repo-root entry point only clears cookies; Jacktook uses jacktook_radar.api."""

    def run_entry(self, *args):
        path = os.path.join(REPO, "radar.py")
        spec = importlib.util.spec_from_file_location("radar_entry_api", path)
        entry = importlib.util.module_from_spec(spec)
        with mock.patch.object(sys, "argv", [path, *args]):
            spec.loader.exec_module(entry)
        return entry

    def test_no_legacy_jacktook_adapter(self):
        code = Path(REPO, "radar.py").read_text(encoding="utf-8")
        for legacy in ("import jacktook", "provider_base", "Provider", "register("):
            self.assertNotIn(legacy, code)
        root = ElementTree.parse(os.path.join(REPO, "addon.xml")).getroot()
        self.assertNotIn("plugin.video.jacktook", [e.get("addon") for e in root.iter("import")])

    def test_clear_cookies_dispatch(self):
        imported = []

        def find_spec(name, path=None, target=None):
            if name == "jacktook" or name.startswith("jacktook."):
                imported.append(name)
                raise ModuleNotFoundError("No module named %r" % name, name=name)

        finder = types.SimpleNamespace(find_spec=find_spec)
        with mock.patch.object(sys, "path", [SITE, REPO, *sys.path]), \
             tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(importlib.import_module("radar_engine.client"), "PATH_TEMP", tmp), \
             mock.patch.dict(sys.modules), \
             mock.patch.object(sys, "meta_path", [finder, *sys.meta_path]):
            sys.modules.pop("jacktook", None)
            cookies = Path(tmp, "radar", "common_cookies.jar")
            cookies.parent.mkdir()
            cookies.write_text("old cookies", encoding="utf-8")
            self.run_entry()
            self.run_entry("unknown")
            self.assertTrue(cookies.exists())
            self.run_entry("clear_cookies")
            self.assertFalse(cookies.exists())
        self.assertEqual(imported, [])

    def test_launching_from_program_addons_opens_radar_settings(self):
        opened = []

        def open_settings(addon):
            opened.append(addon.radar)

        with mock.patch.object(sys, "path", [SITE, REPO, *sys.path]), \
             tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(importlib.import_module("radar_engine.client"), "PATH_TEMP", tmp), \
             mock.patch.object(Addon, "openSettings", open_settings, create=True):
            self.run_entry()
            self.assertEqual(opened, [True])
            self.run_entry("unknown")
            self.run_entry("clear_cookies")
        self.assertEqual(opened, [True])

if __name__ == "__main__":
    unittest.main()
