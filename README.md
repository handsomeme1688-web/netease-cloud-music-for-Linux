<div align="center">
  <img src="assets/netease-cloud-music-512.png" width="84" height="84" alt="">
  <h1>网易云音乐 · Linux 桌面版</h1>
  <p>在 Debian 和 Ubuntu 上听自己的歌单，跟着桌面歌词唱，随手管理音乐云盘。</p>
  <p><b>简体中文</b> · <a href="README.en.md">English</a></p>
  <p><a href="https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/">项目官网</a> · <a href="https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/latest">下载 DEB</a> · <a href="#install">APT 安装</a> · <a href="https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues">反馈问题</a></p>
</div>

[![网易云音乐 Linux 客户端的实际播放界面](website/static/player.webp)](https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/)

这是一款非官方网易云音乐 Linux 客户端。它在独立的 GTK 3 窗口中加载[网易云音乐网页播放器](https://music.163.com/st/webplayer)，用 Python、WebKitGTK 和 GStreamer 接入桌面与音频系统。无需另装 Chrome、Chromium 或 Electron。

## 可以用它做什么

| 功能 | 使用方式 |
| --- | --- |
| **听歌与音质** | 扫码登录，选择标准、极高、无损、Hi-Res 等音质。在播放栏查看实际档位，切歌可选淡入淡出或混音。 |
| **桌面歌词** | 按 `Ctrl+D` 打开独立歌词窗口。支持逐字高亮、长句滚动、位置锁定和颜色调整。 |
| **音乐云盘** | 多选上传，匹配曲库信息，在线播放或批量下载自己上传的原文件。 |
| **缓存与下载** | 重播时复用本地缓存。按歌曲或歌单下载，分别设置缓存和下载的位置。 |
| **桌面控制** | 在系统媒体面板控制播放。窗口适配高分屏和小屏幕，支持 Wayland 和 X11。 |

<a id="install"></a>
## 安装

需要联网的 Debian 或 Ubuntu 桌面、会话 D-Bus 和音频输出。应用使用直连。**选择一种安装方式即可**。从源码版切换到系统包时，先在原源码目录执行 `bash uninstall.sh`，保留登录和设置，避免旧启动项覆盖系统入口。

### 使用 APT，方便以后升级

首次添加项目签名源时需要 `curl` 和 `sudo`。下面的命令把公钥及其指纹限定在本项目的软件源中。已安装本地 DEB 的用户也可以直接运行。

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

后续只升级网易云音乐，保留登录、缓存和设置。

```bash
sudo apt update && sudo apt install --only-upgrade netease-cloud-music-webkit
```

### 直接安装 DEB

下载 [v1.4.1 安装包](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/download/v1.4.1/netease-cloud-music-webkit_1.4.1_all.deb)（[SHA-256 校验值](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/download/v1.4.1/SHA256SUMS)），在下载目录执行以下命令。后续版本见 [Releases](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/latest)。

```bash
sudo apt install ./netease-cloud-music-webkit_1.4.1_all.deb
```

### 从源码安装到当前用户

在[源码包](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/releases/latest)解压目录或仓库根目录运行。第一个脚本使用 APT 安装依赖，第二个脚本以当前桌面用户身份运行。

```bash
bash install-dependencies.sh
bash install.sh
```

安装后，在应用菜单的「影音」中查找「网易云音乐」，也可以搜索 `NetEase` 或 `wangyiyun`。首次打开后点击右上角「登录」扫码。

## 使用指南

**播放与音质**　「设置 → 播放」、播放栏和歌曲详情共用默认音质。切换后会按实际可用档位继续播放。曲库和音质由网易云及账号权限决定，部分歌曲可选高清臻音、超清母带等。缺少 AV3A 解码能力时，臻音全景声会显示为灰色。

**缓存与过渡**　播放前先缓冲，当前歌曲下载完成后按顺序预载最多三首，优先保证当前播放。完整且通过校验的缓存可以跨会话复用。在「设置 → 播放」更换缓存目录后，新文件写入所选目录下的 `netease-cloud-music-audio`，旧缓存保留在原处。歌曲过渡可设为 1～12 秒。混音时两首歌短暂重叠，缓冲不足时优先播放新歌。

**下载队列**　在播放栏音质左侧查看进度。可从收藏旁的下载按钮、右键菜单、歌单页或「批量操作」发起下载。设置中可选下载位置、音质和并发数（1～10，默认 2）。歌曲行的对勾表示已下载该档位。支持极高 MP3、无损 FLAC，以及服务端提供的超清母带和沉浸环绕声。加密 NCM 文件原样保存，缺少加密文件的受保护授权会跳过。

**我的音乐网盘**　单文件最多 1 GB。上传后自动匹配曲库，失败时保留原歌曲。点击「同步歌曲信息」可批量匹配已有歌曲，结果会写入账号，其他客户端刷新后可读取歌词、封面和专辑。要保存原文件，请在「批量操作」中勾选歌曲并点击「下载选中」。

**桌面歌词**　点击播放栏的「词」或按 `Ctrl+D`。有逐字时间轴时跟随原时间轴，否则按行估算高亮进度。解锁后悬停即可控制播放、拖动窗口或改样式，锁定后仅保留解锁入口。

**窗口**　拖动顶部空白区或搜索框右侧移动窗口，双击可最大化或还原。拖动边角调整大小。默认 1080×720，常规最小 800×540 逻辑像素。小屏幕会按可用空间调整窗口、播放栏和网页缩放。关闭窗口会停止播放。

| 快捷键 | 操作 |
| --- | --- |
| `Ctrl+D` | 显示或隐藏桌面歌词 |
| `Ctrl+R` | 刷新页面 |
| `Ctrl+Shift+R` | 恢复播放器并保留登录 |
| `Ctrl++` / `Ctrl+-` | 放大或缩小界面 |
| `Alt+Home` | 返回播放器首页 |
| `Ctrl+Q` | 退出 |

## 兼容性与排错

[自动检查](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/actions/workflows/compatibility.yml)在 Debian 11、12、13 和 Ubuntu 20.04、22.04、24.04、26.04 容器中安装同一份 DEB，检查启动项、图标、音频插件、卸载和源码回归测试。在部分环境额外检查 GNOME、Plasma、MATE、Cinnamon 和 Xfce 菜单。日常桌面实测环境为 Ubuntu 26.04。

最低要求为 Python 3.8、GTK 3.24 和 WebKitGTK 2.28。优先使用 WebKitGTK 4.1 接口。Ubuntu 部分依赖位于 `universe`，Debian 11 需要可用的历史软件源。

<details>
<summary>完整依赖列表</summary>

| 用途 | 软件包 |
| --- | --- |
| Python | `python3` ≥ 3.8、`python3-gi` ≥ 3.36、`python3-gi-cairo` |
| GTK | `gir1.2-gtk-3.0` ≥ 3.24 |
| WebKitGTK | `gir1.2-webkit2-4.1` ≥ 2.36 或 `gir1.2-webkit2-4.0` ≥ 2.28 |
| HTTP | `gir1.2-soup-3.0`（4.1）或 `gir1.2-soup-2.4`（4.0），随 WebKitGTK 安装 |
| HTTPS | `ca-certificates`、`openssl` |
| 图标 | `librsvg2-common` |
| 音频解码 | `gir1.2-gstreamer-1.0`、`gstreamer1.0-plugins-base`、`gstreamer1.0-plugins-good`、`gstreamer1.0-libav` |
| 音频输出 | `gstreamer1.0-alsa`，以及 `gstreamer1.0-plugins-good` ≥ 1.18 或 `gstreamer1.0-pulseaudio` |
| 中文字体（推荐） | `fonts-noto-cjk` 或 `fonts-wqy-microhei` |
| 会话 D-Bus（推荐） | `dbus-user-session` 或 `dbus-x11` |

其余系统库由 APT 解析安装。Ubuntu 部分依赖位于 `universe`；Debian 11 需使用可用的历史软件源。

</details>

**更新后仍是旧版**　用 `apt-cache policy netease-cloud-music-webkit` 查看候选版本。如果只有 `/var/lib/dpkg/status`，请先添加项目源。`type -a netease-cloud-music` 可检查用户目录是否还有旧版。

**菜单找不到图标**　从 1.4.1 起，桌面入口、窗口和媒体控制共用应用 ID `io.github.neteasecloudmusic.WebPlayer`。请从菜单重新固定失效的旧图标。系统安装可这样核对。

```bash
dpkg -L netease-cloud-music-webkit | grep '/applications/.*\.desktop$'
/usr/bin/netease-cloud-music --check
```

如果入口缺失，用原安装命令加 `--reinstall` 重装。Plasma 6 可在桌面终端刷新菜单，再检查 KDE 菜单编辑器里是否隐藏了该项。

```bash
kbuildsycoca6 --noincremental
kbuildsycoca6 --menutest | grep -F io.github.neteasecloudmusic.WebPlayer.desktop
```

**无法启动或白屏**　完全退出后运行 `netease-cloud-music --check`。若怀疑显卡渲染问题，试用 `WEBKIT_DISABLE_DMABUF_RENDERER=1 netease-cloud-music`。[提交问题](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues/new)时请附上发行版、桌面环境、版本、检查输出及复现步骤，隐去个人信息。

## 卸载

系统包使用 `sudo apt remove netease-cloud-music-webkit`。源码版使用 `bash uninstall.sh`。两者默认保留用户数据。仅当需要清除登录、默认缓存和设置时使用 `bash uninstall.sh --purge`，它会保留下载的歌曲及自定义目录中的缓存。

## 开发与发布

安装运行依赖及 `nodejs` 后，在仓库根目录运行测试并构建。构建还需要 `bash`、`coreutils`、`dpkg`、`tar`、`gzip` 和 `sed`。产物位于 `dist/`。

```bash
python3 -m unittest discover -s tests -v
bash build-package.sh ./dist
```

维护者使用 `dpkg-dev` 和 GnuPG 在签名机器上生成 APT 索引。可通过 `GNUPGHOME` 指定密钥目录。提交并推送 `gh-pages` 中的 `apt/` 以发布新包。

```bash
bash packaging/build-apt-repository.sh '<安装包.deb>' '<gh-pages 检出目录>/apt' '<签名密钥指纹>'
```

官网源文件位于 `website/`。本地预览可用 `python3 -m http.server --directory website`。发布网页时将该目录的内容复制到 `gh-pages` 根目录，保留 `apt/` 和 `.nojekyll`。

## 许可与声明

项目原创代码和文档使用 [MIT 许可证](LICENSE)。本项目由社区独立维护。网易云音乐名称、[标识](https://p3.music.126.net/9z9CeujRSPOPm7Rq2DFw_g==/6674035581283071.jpg)、播放器界面及截图中的第三方素材归各自权利人所有，详见 [NOTICE](NOTICE)。
