# script.jacktook.burst (deprecated stub)

Final release of the old addon id `script.jacktook.burst`. The addon is now
Jacktook Radar (`script.jacktook.radar`).

What it does:

- Version `0.0.102` is higher than the last Burst release, so Kodi offers it as
  an update to existing users.
- It requires `script.jacktook.radar`, so updating installs Radar.
- `<lifecyclestate type="deprecated">` makes Kodi show the addon as deprecated.
- The stub only displays a notification in `default.py`.

Uninstall Jacktook Burst and set up Jacktook Radar separately. Installing Radar
as a dependency does not transfer Burst settings, providers, or overrides.

## Packaging

Zip this folder so the archive root is `script.jacktook.burst/`:

```sh
cd legacy
zip -r script.jacktook.burst-0.0.102.zip script.jacktook.burst -x '*/README.md'
```

## Publishing

Publish `script.jacktook.burst-0.0.102.zip` in the Kodi repository next to
`script.jacktook.radar` (Radar must be available there, otherwise the
dependency cannot be resolved), then regenerate the repository `addons.xml`
and its checksum.
