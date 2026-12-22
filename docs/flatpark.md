# Tretlager on FlatPark

As of 2026-12-22. FlatPark (flatpark.org) builds no app from source; it downloads prebuilt data
at install time (`extra-data`). Agreed in https://github.com/flatpark/flatpark/issues/2375: the
patched Wine is built here and published as a release archive; the FlatPark package pins it by
URL, SHA-256 and size.

## Wine archive

- `build-aux/flatpak/wine.yml`: the Wine module (Wine 11.20 from source, WoW64, 18 patches), used
  by the Flatpak manifest and by the archive build. Change patches there only, raise
  `patches N` with every change.
- `build-aux/flatpak/wine-archive.yml`: builds only that module against `org.kde.Platform//6.11`
  (Wine must be built against the runtime it runs in; prebuilt builds from other systems crashed).
- `.github/workflows/wine-archive.yml`: builds it on GitHub (ubuntu-24.04, flatpak-builder),
  packs `tretlager-wine-<wine>-p<level>-x86_64.tar.zst` (top directory `wine/`, extracts to
  `/app/wine`) and publishes it as release `wine-<wine>-p<level>`. Start it from the Actions tab
  (option *publish*) or by pushing a tag `wine-*`.

## Open

- [x] Test build on tinytin (2026-12-22, 20 cores): Wine 521 MB installed, archive 77 MB
      (`tar.zst -19`), build about 1.5 h with a cold ccache; `wine --version` and a WoW64 prefix
      (856 files in `syswow64`) work in the KDE runtime.
- [ ] First run on GitHub (build time on 4 cores is unknown; job limit is 6 h per job).
- [ ] Test the archive in the Flatpak: unpack to `/app/wine` as `apply_extra.sh` would, start
      Tretlager and Zwift.
- [ ] FlatPark package (`flatpark.yml`, manifest with `extra-data`, `apply_extra.sh`), after the
      first working archive and on the user's word.
- [ ] Permissions to explain to FlatPark: `--allow=multiarch`, `--socket=x11`, `--device=dri`.
