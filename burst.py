# -*- coding: utf-8 -*-

import logging
import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_ROOT, "resources", "site-packages"))
sys.path.insert(0, os.path.join(_ROOT, "resources", "lib"))

from jacktook_radar import api  # noqa: E402

try:
    import jacktook  # noqa: F401
except ModuleNotFoundError as exc:
    if exc.name != "jacktook":
        raise
    Provider = None
else:
    from jacktook.provider_base import Provider, ProviderResult  # noqa: E402


def search(payload, method="general"):
    return api._raw_search(payload, method)


def build_payload(**kwargs):
    return api._payload(**kwargs)


def normalize_titles(title, titles):
    """Jacktook may pass an empty string or a dict of translations.

    Burst's search() expects a dict with lower-case language keys.
    """
    return api._titles(title, titles)


def general_payload(query, silent=False):
    return api._general_payload(query, silent)


def movie_payload(id, title, titles, year, silent=False):
    return api._movie_payload(id, title, titles, year, silent)


def show_payload(id, title, titles, year, silent=False):
    return api._movie_payload(id, title, titles, year, silent)


def season_payload(id, title, season, titles, year, silent=False):
    return api._season_payload(id, title, season, titles, year, silent)


def episode_payload(id, title, season, episode, titles, year, silent=False):
    return api._episode_payload(id, title, season, episode, titles, year, silent)


def to_provider_results(obj):
    return [
        ProviderResult(
            title=item["name"],
            indexer=item["provider"],
            guid=item["uri"],
            quality="",
            seeders=item["seeds"],
            peers=item["peers"],
            size=item["size"] if len(item["size"]) > 0 else 0,
        )
        for item in obj
    ]


if Provider is not None:
    class JacktookProvider(Provider):
        def search(self, query, silent=False):
            s = search(general_payload(query, silent), "general")
            return to_provider_results(s)

        def search_movie(self, id, title, titles="", year="", silent=False):
            logging.debug("search_movie")
            s = search(movie_payload(id, title, titles, year, silent), "movie")
            results = to_provider_results(s)
            logging.debug(results)
            return results

        def search_show(self, id, title, titles="", year="", silent=False):
            logging.debug("search_show")
            s = search(show_payload(id, title, titles, year, silent), "season")
            results = to_provider_results(s)
            logging.debug(results)
            return results

        def search_season(self, id, title, season_number, titles="", year="", silent=False):
            s = search(
                season_payload(id, title, season_number, titles, year, silent), "season"
            )
            return to_provider_results(s)

        def search_episode(
            self,
            id,
            title,
            season_number,
            episode_number,
            titles="",
            year="",
            silent=False,
        ):
            s = search(
                episode_payload(
                    id, title, season_number, episode_number, titles, year, silent
                ),
                "episode",
            )
            return to_provider_results(s)

        def resolve(self, provider_data):
            if isinstance(provider_data, dict):
                return provider_data["url"]
            raise NotImplementedError("Resolve method can't be called on this provider")


def clear_cookies():
    from burst.client import Client

    client = Client()
    cookies = client._locate_cookies()
    logging.info("Removing cookies from %s" % (cookies))
    if os.path.isfile(cookies):
        os.remove(cookies)
        logging.info("Successfully removed cookies file")


action = None
if len(sys.argv) >= 2:
    action = sys.argv[1]

if action and "clear_cookies" in action:
    clear_cookies()
elif Provider is not None:
    JacktookProvider().register()
