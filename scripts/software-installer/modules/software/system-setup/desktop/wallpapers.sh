wallpapers__get_build_dependencies() {
  return 0
}

wallpapers__get_runtime_dependencies() {
  return 0
}

wallpapers__install() {
  return 0
}

wallpapers__configure() {
  local share_dir="$HOME/.local/share"

  if [[ -d "$share_dir/wallpapers" ]]; then
    mv "$share_dir/wallpapers" "$share_dir/wallpapers.bak"
  fi

  mkdir -p "$share_dir"

  local workdir
  workdir="$(lib__tmpdir)"

  (
    cd "$workdir"

    lib__wget_download "https://github.com/FailProger/dotfiles/releases/latest/download/wallpapers.tar.zst"
    tar --zstd -xvf 'wallpapers.tar.zst' -C "$share_dir"

    rm -r 'wallpapers.tar.zst'
  )

  lib__file_write "$HOME/.fehbg" 700 << 'EOF'
#!/bin/sh
feh --no-fehbg --bg-fill "$HOME/.local/share/wallpapers/nothing2-21x9.png"
EOF
}

wallpapers__is_installed() {
  [[ -d "$HOME/.local/share/wallpapers" ]]
}

wallpapers__remove() {
  return 0
}

wallpapers__deconfigure() {
  rm -rf "$HOME/.local/share/wallpapers" "$HOME/.fehbg"
}
