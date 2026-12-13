<div align="center">
  <img src="assets/netease-cloud-music-512.png" width="88" height="88" alt="日落声波图标">
  <h1>Linux 桌面音乐播放器</h1>
  <p>网易云音乐爱好者独立维护的第三方项目</p>
  <p><strong>非官方 · 源码公开 · 仅供非商业使用</strong></p>
  <p><b>简体中文</b> · <a href="README.en.md">English</a></p>
  <p><a href="https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/">项目介绍</a> · <a href="#design">设计与实现</a> · <a href="LICENSE">源码许可</a> · <a href="NOTICE">权利声明</a> · <a href="https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues">问题反馈</a></p>
</div>

我平时在 Linux 上听歌，也常用网易云音乐。写这个项目的初衷，是想让歌词留在桌面上，切歌时手不用离开键盘，换一个工作区也能看到播放状态。

> **关于授权**　这是个人项目，与网易公司无隶属关系。项目源码的非商业许可与平台接入授权相互独立。第三方客户端的接入授权尚待确认。请先查阅[网易云音乐服务条款](https://st.music.163.com/official-terms/service)第 8.5 条和第 10 条。

[![桌面播放与逐字歌词功能示意](website/static/preview.svg)](https://handsomeme1688-web.github.io/netease-cloud-music-for-Linux/)

<p align="center"><sub>原创功能示意图。图中的标题、进度和文字均为演示内容。</sub></p>

<a id="design"></a>
## 设计与实现

项目以 Python 和 GTK 3 构建桌面窗口，使用 WebKitGTK 加载网易云音乐网页播放器，通过脚本衔接网页控件、播放状态和本地桌面。音频处理使用 GStreamer。

| 模块 | 设计要点 |
| --- | --- |
| [桌面歌词](desktop_lyrics.py) | 独立的歌词窗口，根据时间轴逐字高亮。长句可水平滚动，窗口支持锁定和透明度调整。 |
| [系统媒体控制](media_service.py) | 使用 MPRIS 向 Linux 桌面报告播放状态和进度，接收媒体键操作。 |
| [播放与缓冲](stream_player.py) | 播放中的音频优先使用带宽。曲目间可选择淡入淡出或混音，缓冲不足时优先起播。 |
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

- **反馈问题**　请提供发行版、桌面环境、版本、复现步骤和 `netease-cloud-music --check` 的输出。提交前请移除账号、凭据等个人信息。
- **识别旧版本**　`type -a netease-cloud-music` 可以检查用户目录和系统目录中的启动项。新图标和第三方标识随源码更新，历史发布包保留原貌。
- **保留数据卸载**　系统包可用 `sudo apt remove netease-cloud-music-webkit`，用户安装可在对应源码目录运行 `bash uninstall.sh`。默认保留登录、设置、缓存和已下载歌曲。
- **维护项目网站**　源文件位于 `website/`，可用 `python3 -m http.server --directory website` 本地预览。发布时只同步网站文件到 `gh-pages` 的根目录，保留 `apt/` 及 `.nojekyll`。

## 许可与权利说明

项目由网易云音乐爱好者独立开发和维护。作者并非网易员工或代表，与网易无隶属关系。服务名称仅用于识别所涉及的平台。

项目原创代码、文档和图形采用 [PolyForm Noncommercial 1.0.0](LICENSE)，仅限许可证列明的非商业用途。分发时请遵守其中的许可和署名条件，保留 [NOTICE](NOTICE) 中的必要声明。依赖项沿用各自的许可。

这份代码许可不授予任何平台接入、软件、商标、网页界面、歌曲、封面或歌词的使用权。第三方兼容软件、插件及平台内容的使用受[网易云音乐服务条款](https://st.music.163.com/official-terms/service)约束，尤其请阅读第 8.5 条和第 10 条。请先取得所需授权。

如要反馈权利问题，请通过 [GitHub Issues](https://github.com/handsomeme1688-web/netease-cloud-music-for-Linux/issues) 指出相关文件和具体问题，请勿公开账号凭据或个人证件。
