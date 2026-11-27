# Jellyfin plugins

A Jellyfin plugin repository: add one URL to your server and install these
plugins from its catalogue. Updates then show up in the catalogue by themselves.

```
https://devln737.github.io/jellyfin-plugins/manifest.json
```

| Plugin | What it does | Jellyfin |
| --- | --- | --- |
| [Room Members](plugins/room-members/) | Members of a SyncPlay group ("room") see each other's playback position and ping. Used by [Jellyfin Desktop Next](https://github.com/DevLn737/jellyfin-desktop-next). | 12.2 |
| [Shikimori Next](plugins/shikimori-next/) | Metadata from Shikimori for anime. A fork of the Shikimori plugin under its own name: it replaces Shikimori, never install both. | 12.2 |

## Install

1. In Jellyfin open **Dashboard → Plugins → Repositories** (in newer versions:
   **Dashboard → Plugins → Manage repositories**), press **+**, enter any name
   and the URL above, save.
2. Open **Catalogue**, pick a plugin, press **Install**.
3. Restart Jellyfin when the dashboard asks.

Moving from the original Shikimori plugin: uninstall Shikimori, restart, install
Shikimori Next, restart. Library settings, saved Shikimori IDs and the plugin's
settings carry over.

## Checking a download

Each [release](https://github.com/DevLn737/jellyfin-plugins/releases) has the
zip, `SHA256SUMS` and, when signing is set up, `.minisig` signatures and
`minisign.pub` (also at `https://devln737.github.io/jellyfin-plugins/minisign.pub`):

```
sha256sum -c SHA256SUMS
minisign -V -p minisign.pub -m <zip>
```

Jellyfin itself checks the MD5 sum from `manifest.json` after downloading.

---

## Установка (по-русски)

1. В Jellyfin: **Панель управления → Плагины → Репозитории** (или
   **Управление репозиториями**), **+**, любое имя и ссылка выше, сохранить.
2. **Каталог** → нужный плагин → **Установить**.
3. Перезапустить Jellyfin, когда панель попросит.

Переход с оригинального Shikimori: удалить Shikimori, перезапустить, установить
Shikimori Next, перезапустить. Настройки библиотек, сохранённые ID Shikimori и
настройки плагина сохраняются.

---

## How it works (maintainers)

- `plugins/<slug>/plugin.json` describes a plugin: catalogue text, `version`,
  `targetAbi` (the oldest Jellyfin it runs on), `changelog`, and how to build it:
  a project in this repository (`project`) or an external repository at a pinned
  commit (`source`, `project`, `tests`). `files` are the DLLs that go into the zip.
- `.github/workflows/plugins.yml`, on every change: checks that a changed plugin
  has a higher version, builds and tests each plugin
  (`scripts/plugins.py build`), runs its smoke test on a throwaway stock
  Jellyfin, then installs all of them from a local copy of the repository
  (`scripts/repository-test.sh`).
- On `main` it releases every version that has no release yet (tag
  `<slug>-v<version>`; a released version is never rebuilt), then rebuilds
  `manifest.json` from **all** releases and deploys it to GitHub Pages. Older
  versions stay in the catalogue, so a server can roll back, and versions built
  for an older Jellyfin stay available to servers that run it.
- To ship a change: change the code (or the pinned commit), raise `version` in
  `plugin.json` and in the plugin's project, write the `changelog`, merge.
- To build for a new Jellyfin: update the package references, raise the
  version, set the new `targetAbi`.
- Signing: add a minisign secret key (without a password) as the
  `MINISIGN_SECRET_KEY` repository secret; releases made after that carry
  signatures.
- Re-run the workflow by hand (Actions → Plugins → Run workflow) to rebuild the
  manifest without a release.
