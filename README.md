<div align="center">
  <img src="website/static/icon.png" width="88" height="88" alt="网易云音乐Linux客户端（非官方）图标">
  <h1>网易云音乐Linux客户端（非官方）</h1>
  <p>网易云音乐爱好者独立维护的第三方项目</p>
  <p><strong>源码公开 · 仅供非商业使用</strong></p>
  <p><b>简体中文</b> · <a href="README.en.md">English</a></p>
  <p><a href="https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/">项目介绍</a> · <a href="#design">设计与实现</a> · <a href="LICENSE">源码许可</a> · <a href="NOTICE">权利声明</a> · <a href="https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues">问题反馈</a></p>
</div>

我常在 Linux 上听网易云音乐。在网页播放器的基础上，我加入了**音乐下载、音乐云盘、音质选择和逐字桌面歌词**。现在，整理歌单、上传本地收藏和切换音质都能在同一个窗口完成。

> **关于授权**　这是个人项目，与网易公司无隶属关系。项目源码的非商业许可与平台接入授权相互独立。第三方客户端的接入授权尚待确认。请先查阅[网易云音乐服务条款](https://st.music.163.com/official-terms/service)第 8.5 条和第 10 条。

![「我喜欢的音乐」歌单正在播放，窗口下方显示逐字高亮的桌面歌词](website/static/desktop-lyrics.png)

<p align="center"><sub>歌单播放与桌面歌词 · 按 Ctrl+D 显示或隐藏歌词</sub></p>

## 桌面版增加了什么

| 功能 | 使用体验 |
| --- | --- |
| [音乐下载](music_downloads.py) | 下载单曲、勾选的多首歌曲或整张歌单。可指定保存目录，设置同时下载 1 至 10 首，在队列里查看进度。 |
| [音乐云盘](cloud_uploads.py) | 批量上传有权使用的本地音频，逐首查看进度。匹配曲库后可同步歌名和歌手，也能勾选多首取回云盘原文件。 |
| [音质选择](quality_service.py) | 播放菜单提供 9 个选项，包括无损、Hi-Res、超清母带和空间音频。可保存默认偏好，切换时保留播放进度，播放栏显示实际音质。 |
| [桌面歌词](desktop_lyrics.py) | 按 `Ctrl+D` 显示逐字高亮的歌词。长句自动滚动，可拖动、锁定窗口或调整透明度。 |

**播放音质和下载音质可以分开设置。** 下载有极高（MP3）、无损（FLAC）、超清母带和沉浸环绕声 4 档。每首歌的播放与下载权限由平台分别授予，播放还取决于本机解码能力。受保护的下载保留原始 NCM 格式。

| 播放设置 | 下载设置 |
| :---: | :---: |
| [![默认音质、6 秒混音过渡与悬浮歌词](website/static/playback-settings.png)](website/static/playback-settings.png) | [![缓存和下载目录、下载音质与同时下载数量](website/static/download-settings.png)](website/static/download-settings.png) |

<a id="design"></a>
## 设计与实现

项目以 Python 和 GTK 3 构建桌面窗口，使用 WebKitGTK 加载网易云音乐网页播放器，通过脚本衔接网页控件、播放状态和本地桌面。音频处理使用 GStreamer。

| 模块 | 设计要点 |
| --- | --- |
| [系统媒体控制](media_service.py) | 使用 MPRIS 向 Linux 桌面报告播放状态和进度，接收媒体键操作。 |
| [播放与缓冲](stream_player.py) | 优先为当前歌曲分配带宽，提前缓冲后续曲目。切歌时可选择淡入淡出或混音过渡，时长可调为 1 至 12 秒。 |
| [缓存](audio_cache.py) | 区分临时文件与完整音频，校验通过后才保留。音乐缓存与用户下载目录分开管理。 |
| [桌面适配](app.py) | 在 X11 与 Wayland 下处理窗口尺寸、缩放和媒体面板交互。 |

## 兼容性与测试

主要面向 Debian 和 Ubuntu 桌面。[自动化检查](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/actions/workflows/compatibility.yml)使用同一份软件包验证启动项、图标、音频插件和卸载流程，并从源码归档运行回归测试。

| 环境 | 覆盖范围 |
| --- | --- |
| Debian | 11、12、13 |
| Ubuntu | 20.04、22.04、24.04、26.04 |
| 桌面菜单 | 部分环境检查 GNOME、Plasma 5 / 6、MATE、Cinnamon 和 Xfce |

在已备好 Python、PyGObject、GTK 3、WebKitGTK、GStreamer 和 Node.js 的开发环境中，可以运行本地测试。

```bash
python3 -m unittest discover -s tests -v
```

## 已有用户与维护者

- **检查更新**　从 1.4.2 起，设置 → 关于本软件可查看版本、手动检查或关闭自动检查。默认在启动约 10 秒后和运行期间每小时向 GitHub 查询最新正式版，独立请求不携带音乐账号信息。有新版时显示版本号和主要改动，可稍后提醒（24 小时）、跳过该版本或打开发布页。手动检查也能查看已跳过的版本。1.4.1 及更早版本需先通过原安装渠道升级一次。
- **反馈问题**　请提供发行版、桌面环境、版本、复现步骤和 `netease-cloud-music --check` 的输出。提交前请移除账号、凭据等个人信息。
- **Ubuntu 24.04 沙箱启动受限**　如果系统启用了 AppArmor 的非特权用户命名空间限制且未放行 `/usr/bin/bwrap`，启动时可能遇到 `bwrap: setting up uid map: Permission denied`。程序会在启动前检测该问题并给出提示；建议为 `/usr/bin/bwrap` 配置 AppArmor 放行规则以保持网页沙箱隔离，临时启动可选择弹窗中的「仅本次无沙箱启动」或设置 `NETEASE_MUSIC_SANDBOX=off`（也兼容 `WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1`）。设置 `NETEASE_MUSIC_SANDBOX=on` 可严格要求开启沙箱。
- **识别旧版本**　`type -a netease-cloud-music` 可以检查用户目录和系统目录中的启动项。打开「设置 → 关于本软件」可核对运行中的版本。
- **保留数据卸载**　系统包可用 `sudo apt remove netease-cloud-music-webkit`，用户安装可在对应源码目录运行 `bash uninstall.sh`。默认保留登录、设置、缓存和已下载歌曲。
- **维护项目网站**　源文件位于 `website/`，可用 `python3 -m http.server --directory website` 本地预览。发布时只同步网站文件到 `gh-pages` 的根目录，保留 `apt/` 及 `.nojekyll`。

## 许可与权利说明

项目由网易云音乐爱好者独立开发和维护，与网易无隶属关系。应用图标中的网易云音乐标识、截图中的平台界面、专辑封面和歌词归各自权利人所有。

项目原创代码、文档和图形采用 [PolyForm Noncommercial 1.0.0](LICENSE)，仅限许可证列明的非商业用途。分发时请遵守其中的许可和署名条件，保留 [NOTICE](NOTICE) 中的必要声明。依赖项沿用各自的许可。

这份代码许可不授予任何平台接入、软件、商标、网页界面、歌曲、封面或歌词的使用权。第三方兼容软件、插件及平台内容的使用受[网易云音乐服务条款](https://st.music.163.com/official-terms/service)约束，尤其请阅读第 8.5 条和第 10 条。请先取得所需授权。

如要反馈权利问题，请通过 [GitHub Issues](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues) 指出相关文件和具体问题，请勿公开账号凭据或个人证件。
