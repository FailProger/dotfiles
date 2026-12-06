alacritty__get_build_dependencies() {
  local deps='
  rust
  git
  cmake
  make
  g++
  pkg-config
  libfontconfig1-dev
  libxcb-xfixes0-dev
  libxkbcommon-dev
  python3
  '
  echo "$deps"
}

alacritty__get_runtime_dependencies() {
  local deps='
  libfontconfig1
  libfreetype6
  libx11-6
  libxcb1
  libxcb-xfixes0
  libxcb-shape0
  libxcb-render0
  libxkbcommon0
  libxkbcommon-x11-0
  libwayland-client0
  '
  echo "$deps"
}

alacritty__install() {
  local repo=${ALACRITTY_REPO:-https://github.com/alacritty/alacritty}
  local branch=${ALACRITTY_BRANCH:-}
  local patch=${ALACRITTY_PATCH:-}

  if [[ -z "$branch" ]]; then
    branch="$(lib__git_get_latest_release_tag "$repo")"
  fi

  if [[ -z "$patch" ]]; then
    patch=1
  fi

  local alacritty_dir="$PATCHES_DIR/alacritty"
  local workdir
  workdir="$(lib__tmpdir)"

  cd "$workdir"

  git clone --depth 1 -b "$branch" "$repo" alacritty
  cd alacritty

  source "$HOME/.cargo/env"

  rustup override set stable
  rustup update stable

  if [[ $patch -eq 1 ]]; then
    patch -p1 < "$alacritty_dir/my-patches.diff"
  fi

  cargo build --release

  lib__install_binary target/release/alacritty alacritty
}

alacritty__configure() {
  lib__as_root update-alternatives --install /usr/bin/x-terminal-emulator x-terminal-emulator "$(command -v alacritty)" 100

  lib__cp_config 'alacritty'
}

alacritty__is_installed() {
  command -v alacritty > /dev/null 2>&1
}

alacritty__remove() {
  lib__as_root rm -f /usr/local/bin/alacritty
}

alacritty__deconfigure() {
  lib__as_root update-alternatives --remove x-terminal-emulator /usr/local/bin/alacritty 2> /dev/null || true
  rm -rf "$HOME/.config/alacritty"
}
