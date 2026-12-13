<div align="center">
  <img src="assets/netease-cloud-music-512.png" width="88" height="88" alt="Sunset and sound waves">
  <h1>A desktop music player for Linux</h1>
  <p>An independent project by a NetEase Cloud Music listener</p>
  <p><strong>Unofficial · Source available · Noncommercial use only</strong></p>
  <p><a href="README.md">简体中文</a> · <b>English</b></p>
  <p><a href="https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/en/">Website</a> · <a href="#design">Design</a> · <a href="LICENSE">License</a> · <a href="NOTICE">Rights notice</a> · <a href="https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues">Issues</a></p>
</div>

I listen to NetEase Cloud Music on Linux. I started this project to keep lyrics visible on the desktop, change tracks from the keyboard and see what’s playing as I switch workspaces.

> **Authorization**　This personal project is independent of NetEase. Its noncommercial source license is separate from permission to access the platform. Authorization for third-party client access remains unconfirmed. See sections 8.5 and 10 of the [NetEase Cloud Music terms](https://st.music.163.com/official-terms/service).

[![Illustration of desktop playback controls and timed lyrics](website/static/preview.svg)](https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/en/)

<p align="center"><sub>Original feature illustration with sample text, timing and artwork.</sub></p>

<a id="design"></a>
## Design and implementation

The player uses Python and GTK 3 for the desktop window. WebKitGTK loads the NetEase Cloud Music web player. Scripts connect page controls and playback state to the desktop. GStreamer handles native audio processing.

| Component | Design |
| --- | --- |
| [Desktop lyrics](desktop_lyrics.py) | A separate window highlights timed words, scrolls long lines and supports position locking and opacity controls. |
| [Media controls](media_service.py) | MPRIS reports playback state and position to Linux desktop panels and receives media key commands. |
| [Playback and buffering](stream_player.py) | The active track gets bandwidth first. Fades and crossfades yield to playback when buffers run low. |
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

- **Report a problem.** Include your distribution, desktop, app version, steps to reproduce and output from `netease-cloud-music --check`. Remove personal information and credentials first.
- **Identify older versions.** Use `type -a netease-cloud-music` to check user and system launchers. The new icon and third-party labels are in the source tree. Existing release packages keep their original appearance.
- **Remove the app and keep your data.** Use `sudo apt remove netease-cloud-music-webkit` for system packages or `bash uninstall.sh` from the corresponding source directory for per-user installs. Both keep the login, settings, cache and downloads by default.
- **Maintain the website.** Preview `website/` locally with `python3 -m http.server --directory website`. Publish only its contents to the root of `gh-pages`. Preserve `apt/` and `.nojekyll`.

## License and third-party rights

An independent fan maintains this project. The maintainer is not a NetEase employee or representative. The service name identifies the platform. No affiliation or endorsement is claimed.

The original code, documentation and artwork are source-available under [PolyForm Noncommercial 1.0.0](LICENSE). Use is limited to the purposes permitted by the license. Follow its distribution terms and retain the required notice in [NOTICE](NOTICE). Dependencies retain their own licenses.

The project grants no rights to access third-party services or use their software, trademarks, web interfaces, recordings, artwork or lyrics. Review the [NetEase Cloud Music terms](https://st.music.163.com/official-terms/service), particularly sections 8.5 and 10 on third-party clients, plug-ins and protected materials. Obtain the necessary permissions before use.

For rights inquiries, identify the affected files and concern in [GitHub Issues](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues). Keep account credentials and identity documents private.
