# Both the Debian package and the per-user installer ship the same player.
app_id=io.github.neteasecloudmusic.WebPlayer
app_sources=("$source_dir"/{app,media_service,audio_cache,audio_buffer,quality_service,stream_player,desktop_lyrics,music_downloads,cloud_uploads,release_updates}.py)

install_music_files() {
  local app_dir=$1 data_dir=$2 size
  install -d "$app_dir/assets" "$data_dir/applications"
  install -m 0644 "${app_sources[@]}" "$app_dir/"
  install -m 0644 "$source_dir"/assets/*.{svg,js} "$app_dir/assets/"
  # Qt's SVG renderer drops the logo's clipping path and shadow.
  for size in 48 512; do
    install -Dm 0644 "$source_dir/assets/netease-cloud-music-$size.png" \
      "$data_dir/icons/hicolor/${size}x$size/apps/$app_id.png"
  done
}
