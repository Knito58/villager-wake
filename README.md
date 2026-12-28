# Villager Wake

A Fabric modpack for Minecraft 26.3 (Fabric Loader 0.20.1, Java 25).

**Memory:** give the game 8 GB of RAM (8192 MB). Version 2.0.0 needs 2 GB more than 1.3.0.

## Layout

- `prism-index/` holds the mod list as exported from the Prism Launcher instance
  (one `.pw.toml` per mod, each with its CurseForge project and file id).
- `instance/` is a snapshot of the Prism instance settings: `instance.cfg`
  (without local paths and play statistics), `mmc-pack.json`, `options.txt`
  and the shader pack list and options (`instance/shaderpacks/`). Jars,
  worlds, logs, caches and mod configs are not stored here.
- `overrides/jm-presets/` is shipped into the pack as `minecraft/jm-presets/`: JourneyMap
  group presets, the `jm-copy-groups.py` helper and the author's keybinds
  (`keybinds.options.txt`). See the README.txt in that folder.
- `overrides/config/` is the only place for mod configs. It holds only the
  settings that were changed on purpose (Starter Kit,
  Advanced Chimneys, Mineral Chance, Uncraft Everything,
  Waystones, Thief, Configurable Despawn Timer, Your Items Are Safe, Vertical Cut). They
  are copied into the pack.

## Shaders

Shaders run on the official **Iris** (CurseForge project 455508,
`prism-index/irisshaders.pw.toml`), version 1.11.6 for Minecraft 26.3, together
with Sodium. The default shader pack is Complementary Unbound; its settings are
in `instance/shaderpacks/`.

## Billboard API (manual download)

Billboard API is not approved on CurseForge, so it is not in `prism-index/`
and not in the CurseForge pack. Billboard Engine is included and lists it only
as an optional dependency. Anyone who wants Billboard API has to download it
manually from its GitHub page and put the jar into the `mods` folder.

## Building the pack

The workflow **Make CurseForge pack** (Actions tab, run manually) builds `pack/`
(a packwiz pack) from the CurseForge ids in `prism-index/` and
`instance/shaderpacks/`, adds `overrides/`, and writes the CurseForge modpack
zip to `dist/` and a result table to `reports/make-pack.md`.

## Updating the configs

After every instance update run
`python3 tools/filter_configs.py "<instance>/minecraft/config"`.
It rebuilds `overrides/config/` from the allowlist in
`tools/config-allowlist.txt` and removes every other config file. Add a mod
to the allowlist only when its settings were changed on purpose.
