# Shikimori Next

Metadata from [Shikimori](https://shikimori.io) for anime series and movies.
The code lives in [DevLn737/jellyfin-plugin-shikimori](https://github.com/DevLn737/jellyfin-plugin-shikimori)
(branch `compatibility/12.2`); `plugin.json` pins the commit this repository
builds. To ship new code: bump the version in that repository, then put its
commit and the same version into `plugin.json` here.

Shikimori Next replaces the Shikimori plugin; never run both. Switching keeps
library settings, saved Shikimori IDs and the plugin settings: uninstall
Shikimori, restart Jellyfin, install Shikimori Next from the catalogue, restart.
