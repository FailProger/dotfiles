alacritty installation
======================

## Warning

It is not official repo. It is my configuration base on `alacritty`.

For more about this `alacritty` see author: `https://github.com/alacritty/alacritty`.

## How install

1. Clone and patch `alacritty`
2. First patch `my-patches.diff`
3. Build `alacritty` with *cargo*

### Step by step

```
# Clone with repo
git clone --depth 1 'https://github.com/FailProger/dotfiles'
cd dotfiles/patches/alacritty

# Clone `alacritty` from stable release tag and patch.
# In example used v0.17.0. For new stable release see author.
git clone --depth 1 -b 'v0.17.0' 'https://github.com/alacritty/alacritty'
cd alacritty

# Patch
patch -p1 < ../my-patches.diff

# Build
cargo build --release

# Install in /usr/local/bin
sudo install -m 755 target/release/alacritty /usr/local/bin/alacritty
```
