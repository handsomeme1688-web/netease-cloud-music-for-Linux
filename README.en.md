<div align="center">
  <img src="assets/netease-cloud-music-512.png" width="84" height="84" alt="">
  <h1>NetEase Cloud Music for Linux</h1>
  <p>Listen to your playlists, follow lyrics on the desktop and manage your cloud library on Debian and Ubuntu.</p>
  <p><a href="README.md">简体中文</a> · <b>English</b></p>
  <p><a href="https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/en/">Website</a> · <a href="https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/latest">Download DEB</a> · <a href="#install">Install via APT</a> · <a href="https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues">Report an issue</a></p>
</div>

[![The NetEase Cloud Music player running on Linux](website/static/player.webp)](https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/en/)

This unofficial Linux client opens the [NetEase Cloud Music web player](https://music.163.com/st/webplayer) in a dedicated GTK 3 window. It uses Python, WebKitGTK and GStreamer for desktop integration and audio playback. It runs without Chrome, Chromium or Electron. The player interface is primarily in Chinese.

## What you can do

| Feature | How it works |
| --- | --- |
| **Playback** | Sign in with a QR code. Choose a quality up to lossless or Hi-Res, check the actual quality on the player bar and set a crossfade. |
| **Desktop lyrics** | Press `Ctrl+D` for a floating lyrics window with timed highlighting, scrolling, position lock and adjustable colors. |
| **Cloud library** | Upload several tracks, match them to catalog entries, stream them or download your original files in batches. |
| **Cache and downloads** | Replay locally cached tracks, download songs or playlists and set separate folders for each. |
| **Desktop controls** | Use your system media controls on Wayland and X11. The window adapts to small screens and high display scaling. |

<a id="install"></a>
## Installation

Use a Debian or Ubuntu desktop with internet access, session D-Bus and working audio. The player connects directly to the service. **Choose one installation method.** When switching from a source install to a system package, run `bash uninstall.sh` in the old source directory first. This removes the old launcher and keeps your profile.

### Install via APT for future updates

The following commands require `curl` and `sudo`. They install the project signing key and pin its fingerprint to this repository. You can also follow these steps after installing a local DEB.

```bash
(
  set -e
  repo='https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/apt/'
  fingerprint='D85075468B056509564B78D9F85270F94961FB3B'
  key=$(mktemp)
  trap 'rm -f "$key"' EXIT
  curl -fsSL "${repo}archive-key.asc" -o "$key"
  sudo install -D -m 0644 "$key" /etc/apt/keyrings/netease-cloud-music.asc
  printf 'deb [signed-by=/etc/apt/keyrings/netease-cloud-music.asc,%s] %s ./\n' "$fingerprint" "$repo" |
    sudo tee /etc/apt/sources.list.d/netease-cloud-music.list >/dev/null
  sudo apt update
  sudo apt install netease-cloud-music-webkit
)
```

To update just the player while keeping your login, preferences and cache, run the following command.

```bash
sudo apt update && sudo apt install --only-upgrade netease-cloud-music-webkit
```

### Install a local DEB

Download [v1.4.1](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/download/v1.4.1/netease-cloud-music-webkit_1.4.1_all.deb) ([SHA-256 checksums](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/download/v1.4.1/SHA256SUMS)). In the download directory, run the command below. Check [Releases](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/latest) for newer builds.

```bash
sudo apt install ./netease-cloud-music-webkit_1.4.1_all.deb
```

### Install from source for the current user

Run these commands in the extracted [source archive](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/latest) or at the repository root. The first script installs dependencies via APT. Run the second as your regular desktop user.

```bash
bash install-dependencies.sh
bash install.sh
```

Find **网易云音乐** in the Multimedia menu, or search for `NetEase` or `wangyiyun`. Select **登录** at the top right and scan the QR code to sign in.

## Player guide

**Audio quality.** Settings (设置 → 播放), the player bar and track details share a default quality. Changing it switches the current track to an available stream. Catalog access and quality depend on the service and your account. Tracks can offer additional formats such as 高清臻音 and 超清母带. Spatial audio (臻音全景声) is greyed out when AV3A decoding is unavailable.

**Buffering and transitions.** Once the current track has finished downloading, the player can preload up to three more tracks in order. Playback takes priority. Verified files stay in the cache across sessions. Changing the cache folder in playback settings places new files in a `netease-cloud-music-audio` subdirectory and leaves the old cache intact. Choose a fade or crossfade of 1–12 seconds. When buffering falls behind, the new track takes priority over the overlap.

**Download queue.** Open the queue next to the quality selector. Download from the track controls, context menu, playlist page or batch selection (批量操作). Choose a folder, quality and 1–10 parallel downloads in settings. The default is two. A check mark indicates a local copy at that quality. Options include MP3, lossless FLAC, and 超清母带 or 沉浸环绕声 when supplied by the service. Encrypted NCM files are saved as provided. Protected tracks without an available encrypted file are skipped.

**Cloud library.** Open 我的音乐网盘 to upload files up to 1 GB each. Unmatched tracks keep their original entries. Use 同步歌曲信息 to match existing uploads in batches. Matches update your account, so other clients can retrieve lyrics, artwork and album details after a refresh. Choose 批量操作 and 下载选中 to save original files.

**Desktop lyrics.** Select 词 or press `Ctrl+D`. The window follows word timings where available and estimates highlighting from line timings otherwise. Hover to control playback, move the window or change its style. Locking it leaves only the unlock control on hover.

**Window controls.** Drag the empty header area or the space beside the search box. Double-click to maximize or restore. The default size is 1080×720 logical pixels, with a usual minimum of 800×540. Smaller screens adapt the window, player bar and zoom. Closing the window stops playback.

| Shortcut | Action |
| --- | --- |
| `Ctrl+D` | Toggle desktop lyrics |
| `Ctrl+R` | Reload the page |
| `Ctrl+Shift+R` | Recover the player and keep your login |
| `Ctrl++` / `Ctrl+-` | Zoom in or out |
| `Alt+Home` | Return to the player home page |
| `Ctrl+Q` | Quit |

## Compatibility and troubleshooting

[CI](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/actions/workflows/compatibility.yml) installs the same DEB on Debian 11, 12 and 13 and Ubuntu 20.04, 22.04, 24.04 and 26.04. It checks launchers, icons, audio plugins, removal and source tests in containers. Selected jobs also check GNOME, Plasma, MATE, Cinnamon and Xfce menus. The everyday test desktop runs Ubuntu 26.04.

The minimum versions are Python 3.8, GTK 3.24 and WebKitGTK 2.28. The 4.1 WebKitGTK API is preferred. Ubuntu may require `universe`. Debian 11 needs working archive repositories.

<details>
<summary>Runtime packages</summary>

| Component | Packages |
| --- | --- |
| Python | `python3` ≥ 3.8, `python3-gi` ≥ 3.36, `python3-gi-cairo` |
| GTK | `gir1.2-gtk-3.0` ≥ 3.24 |
| WebKitGTK | `gir1.2-webkit2-4.1` ≥ 2.36 or `gir1.2-webkit2-4.0` ≥ 2.28 |
| HTTP | `gir1.2-soup-3.0` (4.1) or `gir1.2-soup-2.4` (4.0), supplied with WebKitGTK |
| HTTPS and icons | `ca-certificates`, `openssl`, `librsvg2-common` |
| Audio | `gir1.2-gstreamer-1.0`, `gstreamer1.0-plugins-base`, `gstreamer1.0-plugins-good`, `gstreamer1.0-libav` |
| Output | `gstreamer1.0-alsa` and either `gstreamer1.0-plugins-good` ≥ 1.18 or `gstreamer1.0-pulseaudio` |
| Recommended | `fonts-noto-cjk` or `fonts-wqy-microhei`, plus `dbus-user-session` or `dbus-x11` |

</details>

**An older version still opens.** Check `apt-cache policy netease-cloud-music-webkit`. If it lists only `/var/lib/dpkg/status`, add the APT source above. Run `type -a netease-cloud-music` to check for an older per-user launcher.

**Missing menu icon.** As of 1.4.1, the launcher, window and media controls share the app ID `io.github.neteasecloudmusic.WebPlayer`. Pin the new menu entry again if an old shortcut stops working. For system packages, check the installed launcher and runtime.

```bash
dpkg -L netease-cloud-music-webkit | grep '/applications/.*\.desktop$'
/usr/bin/netease-cloud-music --check
```

If the file is missing, add `--reinstall` to your install command. On Plasma 6, refresh the menu and check the KDE menu editor for hidden entries.

```bash
kbuildsycoca6 --noincremental
kbuildsycoca6 --menutest | grep -F io.github.neteasecloudmusic.WebPlayer.desktop
```

**Startup failure or blank window.** Quit the app and run `netease-cloud-music --check`. For graphics issues, try `WEBKIT_DISABLE_DMABUF_RENDERER=1 netease-cloud-music`. When [reporting a problem](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues/new), include your distribution, desktop, app version, diagnostic output and steps to reproduce. Remove personal details first.

## Uninstall

Use `sudo apt remove netease-cloud-music-webkit` for system packages or `bash uninstall.sh` for per-user installs. Both keep user data by default. Use `bash uninstall.sh --purge` only to remove your login, default cache and preferences. Downloads and custom cache directories are preserved.

## Development and publishing

Install the runtime packages and `nodejs`. Building also requires `bash`, `coreutils`, `dpkg`, `tar`, `gzip` and `sed`. Run from the repository root. Packages are written to `dist/`.

```bash
python3 -m unittest discover -s tests -v
bash build-package.sh ./dist
```

Maintainers use `dpkg-dev` and GnuPG on the signing machine. Set `GNUPGHOME` to select the key directory, then commit and push the updated `apt/` directory on `gh-pages`.

```bash
bash packaging/build-apt-repository.sh '<package.deb>' '<gh-pages checkout>/apt' '<signing key fingerprint>'
```

Preview the site with `python3 -m http.server --directory website`. To publish it, copy the contents of `website/` to the root of `gh-pages`, preserving `apt/` and `.nojekyll`.

## License and attribution

The project's original code and documentation are available under the [MIT License](LICENSE). This is an independent, community-maintained client. The NetEase Cloud Music name, [logo](https://p3.music.126.net/9z9CeujRSPOPm7Rq2DFw_g==/6674035581283071.jpg), player interface and third-party materials in screenshots belong to their respective rights holders. See [NOTICE](NOTICE).
