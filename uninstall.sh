#!/usr/bin/env bash
set -euo pipefail

purge=false
if [[ $# -gt 1 ]] || [[ $# -eq 1 && $1 != --purge ]]; then
  printf '用法：%s [--purge]\n默认保留用户数据；--purge 同时删除登录数据、默认缓存和设置。\n' "$0" >&2
  exit 2
fi
if [[ ${1:-} == --purge ]]; then
  purge=true
fi
if [[ ${EUID:-$(id -u)} -eq 0 ]]; then
  printf '请以安装时的桌面用户运行此脚本，不要使用 sudo。\n' >&2
  exit 1
fi
case ${XDG_DATA_HOME:-} in
  /*) data_home=$XDG_DATA_HOME ;;
  *) data_home="$HOME/.local/share" ;;
esac
case ${XDG_CACHE_HOME:-} in
  /*) cache_home=$XDG_CACHE_HOME ;;
  *) cache_home="$HOME/.cache" ;;
esac
case ${XDG_CONFIG_HOME:-} in
  /*) config_home=$XDG_CONFIG_HOME ;;
  *) config_home="$HOME/.config" ;;
esac
case ${XDG_BIN_HOME:-} in
  /*) bin_home=$XDG_BIN_HOME ;;
  *) bin_home="$HOME/.local/bin" ;;
esac
app_id=io.github.neteasecloudmusic.WebPlayer
data_dir="$data_home/netease-cloud-music"
app_dir="$data_dir/app"
cache_dir="$cache_home/netease-cloud-music"
config_dir="$config_home/netease-cloud-music"
rm -f -- "$bin_home/netease-cloud-music" \
  "$data_home/applications/$app_id.desktop" \
  "$data_home/icons/hicolor/"{48x48,512x512}"/apps/$app_id.png" \
  "$app_dir/"{app,media_service,audio_buffer,audio_cache,quality_service,stream_player,desktop_lyrics,music_downloads,cloud_uploads,release_updates}.py \
  "$app_dir/assets/"*.{js,svg} "$app_dir/"{uninstall.sh,LICENSE,NOTICE}
rm -rf -- "$app_dir/__pycache__"
rmdir -- "$app_dir/assets" "$app_dir" 2>/dev/null || true
if "$purge"; then
  rm -f -- "$data_dir/cookies.sqlite" "$data_dir/cookies.sqlite-shm" "$data_dir/cookies.sqlite-wal" \
    "$cache_dir/playback.log" "$cache_dir/playback.log.1" \
    "$config_dir/"{window,audio-cache,downloads,playback-transition,desktop-lyrics,updates}.{json,tmp}
  rm -rf -- "$data_dir/webkit" "$cache_dir/webkit"
  if [[ -d "$cache_dir/audio" ]]; then
    find "$cache_dir/audio" -maxdepth 1 -regextype posix-extended -type f \
      \( -name '.track-*' -o -regex '.*/[0-9a-f]{32}-[0-9]+\.[a-z0-9]+' \) -delete
    rmdir -- "$cache_dir/audio" 2>/dev/null || true
  fi
  rmdir -- "$config_dir" "$cache_dir" 2>/dev/null || true
  printf '已卸载用户安装的网易云音乐，并删除登录数据、默认缓存和设置。\n'
else
  printf '已卸载用户安装的网易云音乐，已保留用户数据。\n'
fi
rmdir -- "$data_dir" 2>/dev/null || true
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$data_home/applications" >/dev/null 2>&1 || true
fi
