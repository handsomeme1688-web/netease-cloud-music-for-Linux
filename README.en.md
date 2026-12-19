<div align="center">
  <img src="website/static/icon.png" width="88" height="88" alt="NetEase Cloud Music Client for Linux (Unofficial) app icon">
  <h1>NetEase Cloud Music Client for Linux (Unofficial)</h1>
  <p>An independent project by a NetEase Cloud Music listener</p>
  <p><strong>Source available · Noncommercial use only</strong></p>
  <p><a href="README.md">简体中文</a> · <b>English</b></p>
  <p><a href="https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/en/">Website</a> · <a href="#design">Design</a> · <a href="LICENSE">License</a> · <a href="NOTICE">Rights notice</a> · <a href="https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues">Issues</a></p>
</div>

I listen to NetEase Cloud Music on Linux. I extended the web player with **music downloads, a personal cloud library, audio quality controls and word-by-word desktop lyrics**. I can now organize playlists, upload my own recordings and switch quality in one window.

> **Authorization**　This personal project is independent of NetEase. Its noncommercial source license is separate from permission to access the platform. Authorization for third-party client access remains unconfirmed. See sections 8.5 and 10 of the [NetEase Cloud Music terms](https://st.music.163.com/official-terms/service).

![A track playing in the Liked Songs playlist with desktop lyrics highlighted word by word below the window](website/static/desktop-lyrics.png)

<p align="center"><sub>Playlist playback with desktop lyrics · Press Ctrl+D to show or hide lyrics</sub></p>

## What the desktop app adds

| Feature | What you can do |
| --- | --- |
| [Music downloads](music_downloads.py) | Save one track, a selection or a whole playlist. Choose a destination folder, set the queue to download 1 to 10 tracks at a time and follow progress. |
| [Personal cloud library](cloud_uploads.py) | Upload your recordings in batches and track each file. Match them against the catalog to sync titles and artists, or select multiple originals to download. |
| [Audio quality](quality_service.py) | Choose from 9 playback options, including lossless, Hi-Res, studio master and spatial audio. Save a default or switch mid-song without losing your place. The player shows the actual quality. |
| [Desktop lyrics](desktop_lyrics.py) | Press `Ctrl+D` for word-by-word highlighting and scrolling lines. Move or lock the lyrics window and adjust its opacity. |

**Playback and download quality are separate settings.** The four download presets are high-quality MP3, lossless FLAC, studio master and immersive surround. The service grants playback and download rights separately for each track. Playback also depends on local codec support. Protected downloads retain their original NCM format.

| Playback settings | Download settings |
| :---: | :---: |
| [![Default audio quality, a six-second crossfade and desktop lyrics](website/static/playback-settings.png)](website/static/playback-settings.png) | [![Cache and download folders, audio quality and simultaneous downloads](website/static/download-settings.png)](website/static/download-settings.png) |

<a id="design"></a>
## Design and implementation

The player uses Python and GTK 3 for the desktop window. WebKitGTK loads the NetEase Cloud Music web player. Scripts connect page controls and playback state to the desktop. GStreamer handles native audio processing.

| Component | Design |
| --- | --- |
| [Media controls](media_service.py) | MPRIS reports playback state and position to Linux desktop panels and receives media key commands. |
| [Playback and buffering](stream_player.py) | The player prioritizes the current track while buffering upcoming songs. Fades and crossfades can last from 1 to 12 seconds. |
| [Cache](audio_cache.py) | Partial files stay separate until verified. The audio cache and user downloads live in different directories. |
| [Desktop integration](app.py) | The window adapts to display scaling and work area constraints under X11 and Wayland. |

## Compatibility and tests

The project targets Debian and Ubuntu desktops. [CI](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/actions/workflows/compatibility.yml) checks launchers, icons, audio plugins and package removal using the same package across distributions. It runs regression tests from the source archive.

| Environment | Coverage |
| --- | --- |
| Debian | 11, 12, 13 |
| Ubuntu | 20.04, 22.04, 24.04, 26.04 |
| Desktop menus | Selected jobs cover GNOME, Plasma 5 and 6, MATE, Cinnamon and Xfce |

With Python, PyGObject, GTK 3, WebKitGTK, GStreamer and Node.js available in your development environment, run the local tests from the repository root.

```bash
python3 -m unittest discover -s tests -v
```

## Existing installations and maintenance

- **Check for updates.** Starting with 1.4.2, Settings → About this app shows the current version, a manual check and an automatic check toggle. By default, the app queries GitHub for the latest stable release about 10 seconds after startup and hourly thereafter, without sending music account data. Review the version and highlights, postpone for 24 hours, skip that version or open its release page. Manual checks include skipped versions. Users on 1.4.1 or earlier need to upgrade once through their existing installation channel.
- **Report a problem.** Include your distribution, desktop, app version, steps to reproduce and output from `netease-cloud-music --check`. Remove personal information and credentials first.
- **Ubuntu 24.04 sandbox restrictions.** If AppArmor restricts unprivileged user namespaces without an allow profile for `/usr/bin/bwrap`, WebKitGTK sandboxing fails with `bwrap: setting up uid map: Permission denied`. The app detects this before opening the web context and explains the options. Adding an AppArmor profile for `/usr/bin/bwrap` keeps the sandbox enabled; for temporary runs you can confirm the prompt or set `NETEASE_MUSIC_SANDBOX=off` (or `WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1`). Set `NETEASE_MUSIC_SANDBOX=on` to require sandboxing strictly.
- **Identify older versions.** Use `type -a netease-cloud-music` to check user and system launchers. Open Settings → About this app to see which version is running.
- **Remove the app and keep your data.** Use `sudo apt remove netease-cloud-music-webkit` for system packages or `bash uninstall.sh` from the corresponding source directory for per-user installs. Both keep the login, settings, cache and downloads by default.
- **Maintain the website.** Preview `website/` locally with `python3 -m http.server --directory website`. Publish only its contents to the root of `gh-pages`. Preserve `apt/` and `.nojekyll`.

## License and third-party rights

A fan maintains this project independently of NetEase. The NetEase Cloud Music logo and the platform interface, album covers and lyrics shown in the screenshots belong to their respective rights holders.

The original code, documentation and artwork are source-available under [PolyForm Noncommercial 1.0.0](LICENSE). Use is limited to the purposes permitted by the license. Follow its distribution terms and retain the required notice in [NOTICE](NOTICE). Dependencies retain their own licenses.

The project grants no rights to access third-party services or use their software, trademarks, web interfaces, recordings, artwork or lyrics. Review the [NetEase Cloud Music terms](https://st.music.163.com/official-terms/service), particularly sections 8.5 and 10 on third-party clients, plug-ins and protected materials. Obtain the necessary permissions before use.

For rights inquiries, identify the affected files and concern in [GitHub Issues](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues). Keep account credentials and identity documents private.
