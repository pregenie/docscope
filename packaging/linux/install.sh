#!/bin/sh
# Per-user installation; never touches source folders or the writable profile.
set -eu
bundle_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
install_dir="${XDG_DATA_HOME:-$HOME/.local/share}/docscope-application"
applications_dir="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$install_dir" "$applications_dir"
new_dir="$install_dir/new-$$"
mkdir "$new_dir"
cp -R "$bundle_dir/DocScope/." "$new_dir/"
"$new_dir/DocScope" --version >/dev/null
if [ -d "$install_dir/current" ]; then
  mv "$install_dir/current" "$install_dir/previous-$(date +%Y%m%d%H%M%S)"
fi
mv "$new_dir" "$install_dir/current"
cat > "$applications_dir/docscope.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=DocScope
Comment=Browse, read and search local documents
Exec="$install_dir/current/DocScope"
Terminal=false
Categories=Office;Utility;
EOF
if [ -f "$install_dir/current/_internal/icons/docscope.png" ]; then
  printf 'Icon=%s\n' "$install_dir/current/_internal/icons/docscope.png" >> "$applications_dir/docscope.desktop"
fi
chmod +x "$applications_dir/docscope.desktop"
printf '%s\n' 'DocScope is installed. Open it from your application menu.'
