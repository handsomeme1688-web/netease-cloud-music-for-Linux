#!/usr/bin/env bash
set -euo pipefail
umask 022

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
output_dir=${1:-"$source_dir/dist"}
source "$source_dir/packaging/install-files.sh"
package_name=netease-cloud-music-webkit

for command in dpkg-deb tar gzip install python3 mkdir mktemp cp chmod du cut sed; do
  if ! command -v "$command" >/dev/null 2>&1; then
    printf '缺少构建工具：%s\n' "$command" >&2
    exit 1
  fi
done
if [[ ! -f "$source_dir/app.py" ]]; then
  printf '找不到 app.py，请先准备完整源码。\n' >&2
  exit 1
fi

mkdir -p -- "$output_dir"
output_dir=$(cd -- "$output_dir" && pwd)
build_dir=$(mktemp -d -t netease-cloud-music-build.XXXXXXXX)
trap 'rm -rf -- "$build_dir"' EXIT
stage="$build_dir/package"
docs="$stage/usr/share/doc/$package_name"
install -d "$stage/DEBIAN" "$stage/usr/bin" "$docs"
install -m 0644 "$source_dir/packaging/control" "$stage/DEBIAN/control"
install -m 0755 "$source_dir/packaging/netease-cloud-music" "$stage/usr/bin/netease-cloud-music"
install_music_files "$stage/usr/share/netease-cloud-music" "$stage/usr/share"
install -m 0644 "$source_dir/packaging/$app_id.desktop" "$stage/usr/share/applications/"
install -m 0644 "$source_dir/README.md" "$docs/README.zh-CN.md"
install -m 0644 "$source_dir/README.en.md" "$source_dir/NOTICE" "$docs/"
install -m 0644 "$source_dir/LICENSE" "$docs/copyright"
# Keep document links useful without shipping a second copy of the website.
homepage=$(sed -n 's/^Homepage: //p' "$stage/DEBIAN/control")
sed -i -e "s|website/static/|${homepage}static/|g" \
  -e "s|assets/netease-cloud-music-512.png|${homepage}static/icon.png|g" \
  -e 's|](\([a-z_]*\.py\))|](../../netease-cloud-music/\1)|g' \
  -e 's/href="README.md"/href="README.zh-CN.md"/g; s/LICENSE/copyright/g' "$docs"/README.*.md
installed_size=$(du -sk -- "$stage/usr" | cut -f1)
printf 'Installed-Size: %s\n' "$installed_size" >> "$stage/DEBIAN/control"

version=$(sed -n 's/^Version: //p' "$stage/DEBIAN/control")
deb_path="$output_dir/${package_name}_${version}_all.deb"
dpkg-deb -Zgzip --root-owner-group --build "$stage" "$deb_path"

archive_root="$build_dir/netease-cloud-music-$version"
install -d "$archive_root"
cp -R -- "${app_sources[@]}" "$source_dir"/{assets,packaging,website} \
  "$source_dir/build-package.sh" "$source_dir/install.sh" "$source_dir/install-dependencies.sh" \
  "$source_dir/uninstall.sh" "$source_dir"/{README.md,README.en.md,LICENSE,NOTICE,.gitignore} "$archive_root/"
install -d "$archive_root/tests"
install -m 0644 "$source_dir/tests/"*.py "$archive_root/tests/"
install -d "$archive_root/.github/workflows"
install -m 0644 "$source_dir/.github/workflows/compatibility.yml" "$archive_root/.github/workflows/compatibility.yml"
chmod -R a+rX "$archive_root"
tar -C "$build_dir" --owner=0 --group=0 -czf \
  "$output_dir/netease-cloud-music-${version}-source.tar.gz" "netease-cloud-music-$version"
printf '已生成安装包：%s\n已生成源码包：%s\n' \
  "$deb_path" "$output_dir/netease-cloud-music-${version}-source.tar.gz"
