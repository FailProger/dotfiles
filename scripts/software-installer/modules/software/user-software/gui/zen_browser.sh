zen_browser__get_build_dependencies() {
  local deps='
  ca-certificates
  wget
  xz-utils
  '
  echo "$deps"
}

zen_browser__get_runtime_dependencies() {
  return 0
}

zen_browser__install() {
  lib__wget_download 'https://github.com/zen-browser/desktop/releases/latest/download/zen.linux-x86_64.tar.xz'

  lib__as_root rm -rf /opt/zen /opt/zen_*
  lib__as_root mkdir -p /opt
  lib__as_root tar -xJvf 'zen.linux-x86_64.tar.xz' -C /opt

  if [[ ! -d /opt/zen ]]; then
    lib__as_root mv /opt/zen* /opt/zen
  fi

  rm -f 'zen.linux-x86_64.tar.xz'
}

zen_browser__configure() {
  local zen_dir="$HOME/.config/zen"

  if [[ -d "$zen_dir/Profiles" ]]; then
    mv "$zen_dir/Profiles" "$zen_dir/Profiles.bak"
  fi

  mkdir -p "$zen_dir"

  local workdir
  workdir="$(lib__tmpdir)"

  (
    cd "$workdir"

    lib__wget_download "https://github.com/FailProger/dotfiles/releases/latest/download/zen-profiles.tar.xz"
    tar -xJvf 'zen-profiles.tar.xz' -C "$zen_dir"

    rm -f 'zen-profiles.tar.xz'
  )

  lib__as_root chmod 755 /opt/zen/zen
  lib__as_root ln -sf /opt/zen/zen /usr/local/bin/zen

  lib__file_write '/usr/local/share/applications/zen.desktop' 644 << EOF
[Desktop Entry]
Version=1.0
Name=Zen
Comment=Beautifully designed browser
GenericName=Web Browser
Keywords=Internet;WWW;Browser;Web;Explorer
Exec=zen
Terminal=false
X-MultipleArgs=false
Type=Application
Icon=/opt/zen/browser/chrome/icons/default/default128.png
Categories=Network;WebBrowser;
MimeType=text/html;text/xml;application/xhtml+xml;application/xml;application/rss+xml;application/rdf+xml;image/gif;image/jpeg;image/png;x-scheme-handler/http;x-scheme-handler/https;x-scheme-handler/ftp;x-scheme-handler/chrome;video/webm;application/x-xpinstall;
StartupNotify=true
EOF

  lib__file_write "$HOME/.local/share/applications/zen-scalpel.desktop" 644 << EOF
[Desktop Entry]
Version=1.0
Name=Scalpel
Comment=OSINT designed browser
GenericName=Web Browser
Keywords=Internet;WWW;Browser;Web;Explorer
Exec=zen -P scalpel
Terminal=false
X-MultipleArgs=false
Type=Application
Icon=/opt/zen/browser/chrome/icons/default/default128.png
Categories=Network;WebBrowser;
MimeType=text/html;text/xml;application/xhtml+xml;application/xml;application/rss+xml;application/rdf+xml;image/gif;image/jpeg;image/png;x-scheme-handler/http;x-scheme-handler/https;x-scheme-handler/ftp;x-scheme-handler/chrome;video/webm;application/x-xpinstall;
StartupNotify=true
EOF
}

zen_browser__is_installed() {
  [[ -x /opt/zen/zen ]]
}

zen_browser__remove() {
  lib__as_root rm -rf /opt/zen
}

zen_browser__deconfigure() {
  lib__as_root rm -f /usr/local/bin/zen /usr/local/share/applications/zen.desktop
  rm -rf "$HOME/.local/share/applications/zen-scalpel.desktop" "$HOME/.config/zen"
}
