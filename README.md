# Jacktook Radar

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Kodi 20+](https://img.shields.io/badge/Kodi-20%2B-17B2E7.svg)](https://kodi.tv)

**Jacktook Radar is a torrent search provider for Kodi.** It searches 84 tracker definitions in parallel and returns magnet links and `.torrent` URLs to [Jacktook](https://github.com/Sam-Max/plugin.video.jacktook) or to other addons through its public API. Radar never plays anything by itself.

It is a fork of [Elementum Burst](https://github.com/elgatito/script.elementum.burst), adapted to Jacktook's provider API.

| | |
|---|---|
| **Role** | Provider engine: search only, no playback |
| **Runs on** | Kodi 20+ (Python 3.11) |
| **Providers** | 84 definitions: 47 public, 37 private, 61 enabled by default |
| **Search methods** | General, movie, show, season, episode, anime |
| **License** | MIT |

## Quick start

Requirements: Kodi 20 or newer. Install the [Jacktook](https://github.com/Sam-Max/plugin.video.jacktook) addon if you want to search from Jacktook. Other addons can use the [public API](#using-radar-from-another-addon) without installing Jacktook.

### Install from the Jacktook repository (recommended)

1. Install the **Jacktook Repository** if you have not already.
2. Go to **Add-ons → Install from repository → Jacktook Repository**.
3. Select **Program add-ons → Jacktook Radar → Install**.

### Install from ZIP

1. Download `script.jacktook.radar-*.zip` from [Releases](https://github.com/Sam-Max/script.jacktook.burst/releases).
2. In Kodi, open **Add-ons → Install from zip file** (enable *Unknown sources* first if Kodi asks).
3. Select the downloaded ZIP.

Verify the install: open **Add-ons → Program add-ons**, open Jacktook Radar settings and confirm the provider list loads.

### Switching from Jacktook Burst

Uninstall Jacktook Burst and set up Jacktook Radar separately. If you update to the final Burst release, Kodi installs Radar as a dependency, but Radar uses its own profile and does not transfer Burst settings, providers, or overrides.

## How it works

```
Jacktook ──payload──▶ Burst ──one thread per provider──▶ trackers
                         │
                         ▼
             filter → dedupe → sort → ProviderResult[]
```

1. Jacktook sends a payload with the title, translated titles, year, IMDb id and, when applicable, season and episode.
2. Burst keeps the providers enabled for that content type and starts one thread per provider, all bounded by a single timeout.
3. Each provider is scraped through its JSON definition (parser expressions over HTML) or queried through its JSON API.
4. Results are filtered by resolution, video quality, size, keywords and language, deduplicated by info hash, sorted, capped per provider and returned as `ProviderResult(title, indexer, guid, seeders, peers, size)`.

## Configuration

Settings live under **Add-ons → Program add-ons → Jacktook Radar → Settings**.

| Category | What you control |
|---|---|
| **General** | Custom DNS with public and OpenNIC resolvers, Tor domain aliases, overrides folder, size range in GB, max results per provider (default 10), sort order (Resolution, Seeds, Size or Balanced), timeout (default 25 s), custom user agent |
| **Cookie sync** | Optional encrypted cookie sync through a GitHub Gist, for trackers whose session cookies expire |
| **Public trackers [A .. M]** and **[N .. ]** | Enable providers, set a per-provider domain alias and restrict each one to Movies, Shows or All |
| **Private trackers [A .. M]** and **[N .. ]** | Same controls plus username/password (or passkey) for each tracker |
| **Filtering** | Require resolution, keywords, release type or size; allow results with zero seeders |
| **Resolution** | Keep or drop 4K, 2K, 1080p, 720p, 480p, 240p |
| **Video quality** | Keep or drop BRRip, WEB-DL, HDRip, HDTV, DVD, DVDScr, Screener, 3D, Telesync, CAM, TVRip, IPTVRip, VHSRip, Trailer, Workprint, LINE |
| **Proxy** | Reuse Jacktook proxy settings, custom SOCKS4/5 or HTTP(S) proxy, or Antizapret (Russia) |
| **Advanced** | Per-content size limits, Accept/Block keyword lists (any match) and Require list (all must match), quote filtering, Kodi language matching, anime title source, parser debug logging |
| **Maintenance** | Remove stored cookies |

Private trackers require an account on each site. Enabling a private provider without valid credentials only adds failed logins to the log.

## Providers

| Type | Count | How it is fetched |
|---|---|---|
| Public (HTML) | 41 | Scraped with the provider's parser expressions |
| Public (API) | 6 | JSON API endpoints |
| Private | 37 | Login required; one of them (FileList) uses a JSON API |

<details>
<summary><strong>Public providers (47)</strong></summary>

1337x, AniDUB, AniLibria, AniMaunt, BitSearch, BT4G, Corsaro.red, Cpasbien, ETTV, ExtraNet, ExtraTorrent, EZTV, Filebase, GloTorrents, idope, Il Corsaro Nero, iTorrent, KickAss, Knaben, LE-Production, LimeTorrents, MagnetDL, MegaPeer, NewStudio.TV, Nyaa, PiratBit, RARBG, RuTor, Serialz.tv, Sky torrents, SUMOTorrent, The Pirate Bay, TNTVillage, TorLock, Torrent.by, Torrent9, TorrentDownloads, TorrentFunk, TorrentGalaxy, Torrentio, TorrentZ, Torrentz2K, UIndex, World Wide Torrents, YourBitTorrent, YTS, Zooqle

</details>

<details>
<summary><strong>Private providers (37)</strong></summary>

0day, 3d-tracker.ru, Animelayer, ArabP2P, BaibaKo.TV, bitHUmen, BitNova, BlueBird, electroTorrent, FileList, FileTracker.PL, GimmePeers, HD Torrents, helltorrents, Il Corsaro Blu, IPTorrents, Linkomanija, LostFilm, MVGroup, nCore, Nitro.To, NNM-Club, Rustorka, RuTracker, tfile.me, Torrent.lt, torrent3d.ru, TorrentDay, TorrentLeech, UHDBits, XtremeZone, YggTorrent, Zamunda, Zelka, Ztracker.cc, Гуртом, Кинозал

</details>

API-based providers: AniLibria, Corsaro.red, FileList, RARBG, Torrentio, Torrentz2K and YTS.

23 of the 84 definitions ship disabled because the site is gone, blocked or unmaintained; only enabled providers are searched. Trackers change domains and markup constantly, so a provider that returns nothing is usually a broken definition, not a bug in the engine — open an issue with the tracker name.

## Custom providers and overrides

Definitions are data, not code. Three ways to change them:

| Location | Effect |
|---|---|
| `addon_data/script.jacktook.radar/providers/*.json` | Adds new providers and force-enables them |
| `addon_data/script.jacktook.radar/overrides.json` (or the folder set in **General → Overrides folder**) | Deep-merges changes into built-in definitions |
| `addon_data/script.jacktook.radar/overrides.py` | Python overrides exposing an `overrides` dict |

A definition has these essential fields:

| Field | Purpose |
|---|---|
| `id`, `name` | Unique provider id and display name |
| `base_url` | Search URL template |
| `private` | Requires login fields (`login_path`, `login_object`, `login_failed`) |
| `languages` | Comma-separated language codes |
| `charset` | Page encoding, when it is not UTF-8 |
| `*_keywords` | Query templates per content type, e.g. `{title:original:en} {year}` |
| `parser` | Extraction rules: `row`, `name`, `seeds`, `peers`, `size`, `torrent` or `infohash` |
| `is_api`, `api_format` | API-based provider instead of HTML scraping |
| `public_dns_alias`, `tor_dns_alias` | Alternate domains for blocked or filtered regions |

## Using Radar from another addon

Any Kodi addon can use Radar as a search provider through its public API. Declare the dependency in your `addon.xml`:

```xml
<requires>
    <import addon="script.jacktook.radar" version="0.1.0"/>
</requires>
```

Then import the API:

```python
from jacktook_radar import api

api.API_VERSION                                    # "1"
results = api.search_movie("tt0133093", "The Matrix", year=1999, silent=True)
for r in results:
    print(r["name"], r["resolution"], r["size_label"], r["seeds"], r["uri"])

api.search("big buck bunny")                       # free-text search
api.search_season("tt0944947", "Game of Thrones", 1)
api.search_episode("tt0944947", "Game of Thrones", 1, 2,
                   titles={"en": "Game of Thrones", "es": "Juego de tronos"})
api.search_episode("tt0409591", "Naruto", 1, 5, anime=True)
api.enabled_providers(kind="movie")                # -> ["YTS", "Knaben", ...]
```

Signatures:

```python
api.search(query, silent=False, *, deadline=None)
api.search_movie(imdb_id, title, year=None, titles=None, silent=False, *, deadline=None)
api.search_season(imdb_id, title, season, year=None, titles=None, silent=False, *, deadline=None)
api.search_episode(imdb_id, title, season, episode, year=None, titles=None,
                   anime=False, silent=False, *, deadline=None)
api.enabled_providers(kind="movie")   # kind: general, movie, season, episode or anime
```

`titles` maps language codes to translated titles (keys are lower-cased); it defaults to `{"source": title, "original": title}`.

Pass `deadline=time.monotonic() + 30` to share a 30-second search budget with Radar. `deadline` is an absolute monotonic timestamp, not a duration or wall-clock time. Radar bounds its lock and provider waits, closes its progress dialogs before returning, and returns the results collected before expiry. It does not kill in-flight tracker requests; their late replies cannot update the expired search. Omit `deadline` to use the usual Radar timeouts.

Each search returns a list of dicts:

| Key | Value |
|---|---|
| `name` | Release name |
| `uri` | Magnet link, or torrent URL (may carry `|Header=value` pairs for private trackers) |
| `info_hash` | Info-hash when the provider gives one, else `""` |
| `size` | Size in bytes (`int`, `0` when unknown) |
| `size_label` | Size as the provider shows it, e.g. `"1.5 GB"` (`""` when unknown) |
| `seeds`, `peers` | Integers |
| `provider` | Provider display name, e.g. `"YTS"` |
| `language` | Provider language code, e.g. `"en"` |
| `resolution` | `"4K"`, `"1440p"`, `"1080p"`, `"720p"`, `"SD"` or `"unknown"` |

`silent=True` hides every progress dialog, error dialog and notification during the search; with the default `silent=False` Radar shows them as it does for Jacktook.

Radar always uses its own settings (enabled providers, filters, proxy), never the calling addon's. Searches in one process run one at a time. With no enabled providers a search returns `[]`; tracker and network errors are logged to the Kodi log and never raised.

## Project layout

```
burst.py                      Jacktook entry point: payload builders and provider registration
resources/lib/jacktook_radar/ Public search API for other addons (`from jacktook_radar import api`)
burst/
  burst.py                    Search orchestration, provider threads, result collection
  provider.py                 Scraping pipeline (HTML and API providers)
  filtering.py                Resolution, quality, size, keyword and language filters
  normalize.py                Title and release-name normalization
  client.py                   HTTP client, cookies, proxies, retries
  providers/providers.json    84 tracker definitions
  parser/                     HTML parser inherited from Elementum
resources/settings.xml        Generated Kodi settings
resources/language/           16 translated string catalogs
scripts/                      Maintenance and settings-generation scripts
```

## Development

```bash
# Lint (config in setup.cfg)
python3 -m flake8

# Regenerate resources/settings.xml from providers.json
python3 scripts/generate_settings.py
```

Development dependencies live in `requirements.txt` (`pip install -r requirements.txt`).

Run the automated tests with:

```bash
TMPDIR="$(mktemp -d)" uv run -q --with pytest --with-requirements requirements.txt python -m pytest -q -c /dev/null --rootdir . tests
```

Keep provider-specific logic inside `providers.json`; the Python modules must stay tracker-agnostic.

## Contributing

- **Broken provider**: open an issue with the tracker name, the search that failed and the relevant log lines.
- **New provider**: submit a pull request that adds the definition to `burst/providers/providers.json`, or publish it as a custom provider JSON.
- **Engine changes**: keep the payload and result format compatible with Jacktook.

## Credits

- [@elgatito](https://github.com/elgatito) for Elementum Burst, the base of this project.
- The Elementum Burst contributors who maintain the provider definitions upstream.

## Disclaimer

Jacktook Radar does not host, upload or distribute any content. It only queries publicly available torrent metadata and hands the links to Jacktook. The authors are not affiliated with any tracker.

## License

MIT — see [LICENSE](LICENSE).

Copyright (c) 2024 elgatito (original project)
Copyright (c) 2024-2026 sammax (fork modifications)
