#!/usr/bin/env python3
from __future__ import annotations

import argparse
import math
import os
import random
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageOps, UnidentifiedImageError


DWM_REPO = "https://github.com/bakkeby/dwm-flexipatch.git"
DOTFILES_REPO = "https://github.com/FailProger/dotfiles.git"

# Hue targets in OKLCH degrees.
ANSI_HUE_TARGETS = {
    "red": 25.0,
    "yellow": 95.0,
    "green": 145.0,
    "cyan": 200.0,
    "blue": 260.0,
    "magenta": 335.0,
}

# Base OKLab lightness for readable ANSI colors on a dark background.
ANSI_BASE_LIGHTNESS = {
    "red": 0.64,
    "yellow": 0.84,
    "green": 0.73,
    "cyan": 0.75,
    "blue": 0.68,
    "magenta": 0.67,
}


# --- COLOR MATH (sRGB <-> OKLab/OKLCH, WCAG contrast) ---

RGB = tuple[float, float, float]


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def rgb_to_oklab(rgb: RGB) -> tuple[float, float, float]:
    r, g, b = (srgb_to_linear(c) for c in rgb)
    l_ = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m_ = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s_ = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l = math.copysign(abs(l_) ** (1.0 / 3.0), l_)
    m = math.copysign(abs(m_) ** (1.0 / 3.0), m_)
    s = math.copysign(abs(s_) ** (1.0 / 3.0), s_)
    return (
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def oklab_to_linear(lab: tuple[float, float, float]) -> RGB:
    L, a, b = lab
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l = l_ ** 3
    m = m_ ** 3
    s = s_ ** 3
    return (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def oklab_to_rgb(lab: tuple[float, float, float]) -> RGB:
    # type: ignore[return-value]
    return tuple(linear_to_srgb(c) for c in oklab_to_linear(lab))


def rgb_to_oklch(rgb: RGB) -> tuple[float, float, float]:
    L, a, b = rgb_to_oklab(rgb)
    C = math.hypot(a, b)
    h = math.degrees(math.atan2(b, a)) % 360.0 if C > 1e-9 else 0.0
    return L, C, h


def oklch_to_rgb(L: float, C: float, h: float) -> RGB:
    """Convert OKLCH to sRGB, gamut-mapping by reducing chroma if needed."""
    L = max(0.0, min(1.0, L))
    C = max(0.0, C)
    rad = math.radians(h)

    def linear_at(chroma: float) -> RGB:
        return oklab_to_linear((L, chroma * math.cos(rad), chroma * math.sin(rad)))

    def in_gamut(lin: RGB) -> bool:
        return all(-1e-4 <= c <= 1.0 + 1e-4 for c in lin)

    lin = linear_at(C)
    if not in_gamut(lin):
        lo, hi = 0.0, C
        for _ in range(18):
            mid = (lo + hi) / 2.0
            if in_gamut(linear_at(mid)):
                lo = mid
            else:
                hi = mid
        lin = linear_at(lo)
    return tuple(linear_to_srgb(c) for c in lin)  # type: ignore[return-value]


def relative_luminance(rgb: RGB) -> float:
    r, g, b = (srgb_to_linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(c1: RGB, c2: RGB) -> float:
    l1, l2 = relative_luminance(c1), relative_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def mix_rgb(c1: RGB, c2: RGB, t: float) -> RGB:
    """Mix two colors in OKLab (t=0 -> c1, t=1 -> c2)."""
    lab1, lab2 = rgb_to_oklab(c1), rgb_to_oklab(c2)
    # type: ignore[arg-type]
    return oklab_to_rgb(tuple(a + (b - a) * t for a, b in zip(lab1, lab2)))


def rgb_to_hex(rgb: RGB) -> str:
    return "#" + "".join(f"{round(max(0.0, min(1.0, c)) * 255):02x}" for c in rgb)


def hex_to_rgb(value: str) -> RGB:
    value = value.lstrip("#")
    # type: ignore[return-value]
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def hue_distance(h1: float, h2: float) -> float:
    d = abs(h1 - h2) % 360.0
    return min(d, 360.0 - d)


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


# --- PALETTE EXTRACTION ---

def dist2(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def load_pixels(path: Path, max_size: int = 128) -> list[RGB]:
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info:
            rgba = img.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (0, 0, 0, 255))
            img = Image.alpha_composite(background, rgba).convert("RGB")
        else:
            img = img.convert("RGB")
        img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
        getter = getattr(img, "get_flattened_data", None)
        data = getter() if getter is not None else img.getdata()
        return [
            (r / 255.0, g / 255.0, b / 255.0)
            for (r, g, b) in data
        ]


def kmeans(pixels: list[RGB], k: int = 14) -> list[dict]:
    """Deterministic k-means in OKLab. Returns clusters sorted by weight."""
    if not pixels:
        raise ValueError("image contains no pixels")

    labs = [rgb_to_oklab(p) for p in pixels]
    n = len(labs)
    k = min(k, n)
    rng = random.Random(1337)

    # k-means++ initialization
    centers = [labs[rng.randrange(n)]]
    nearest = [dist2(p, centers[0]) for p in labs]
    for _ in range(1, k):
        total = sum(nearest)
        if total <= 1e-12:
            centers.append(labs[rng.randrange(n)])
            continue
        threshold = rng.random() * total
        acc = 0.0
        idx = n - 1
        for i, d in enumerate(nearest):
            acc += d
            if acc >= threshold:
                idx = i
                break
        centers.append(labs[idx])
        nearest = [min(nearest[i], dist2(labs[i], centers[-1]))
                   for i in range(n)]

    assignments = [-1] * n
    for iteration in range(30):
        sums = [[0.0, 0.0, 0.0, 0.0] for _ in range(k)]
        changed = False
        for i, p in enumerate(labs):
            best = 0
            best_d = dist2(p, centers[0])
            for j in range(1, k):
                d = dist2(p, centers[j])
                if d < best_d:
                    best_d = d
                    best = j
            if assignments[i] != best:
                assignments[i] = best
                changed = True
            s = sums[best]
            s[0] += 1.0
            s[1] += p[0]
            s[2] += p[1]
            s[3] += p[2]
        for j in range(k):
            w = sums[j][0]
            if w > 0:
                centers[j] = (sums[j][1] / w, sums[j][2] / w, sums[j][3] / w)
        if not changed and iteration > 0:
            break

    counts = [0] * k
    for a in assignments:
        counts[a] += 1

    clusters = []
    for j in range(k):
        if counts[j] == 0:
            continue
        L, a, b = centers[j]
        C = math.hypot(a, b)
        h = math.degrees(math.atan2(b, a)) % 360.0 if C > 1e-9 else 0.0
        rgb = oklch_to_rgb(L, C, h)
        clusters.append(
            {
                "weight": counts[j] / n,
                "L": L,
                "C": C,
                "h": h,
                "rgb": rgb,
            }
        )
    clusters.sort(key=lambda c: c["weight"], reverse=True)
    return clusters


def raise_contrast(L: float, C: float, h: float, bg: RGB, minimum: float) -> RGB:
    """Raise lightness until the color reaches `minimum` contrast against bg."""
    for _ in range(40):
        rgb = oklch_to_rgb(L, C, h)
        if contrast_ratio(rgb, bg) >= minimum:
            return rgb
        if L >= 0.98:
            break
        L = min(0.98, L + 0.015)
    rgb = oklch_to_rgb(L, C, h)
    if contrast_ratio(rgb, bg) < minimum:
        # Last resort: blend towards white.
        for step in range(1, 21):
            candidate = mix_rgb(rgb, (1.0, 1.0, 1.0), step / 20.0)
            if contrast_ratio(candidate, bg) >= minimum:
                return candidate
    return rgb


def colors_are_distinct(c1: RGB, c2: RGB) -> bool:
    """Check that two colors are visually separated (not just a lightness step
    of the same hue). Used for the selected title background vs bar background.
    """
    L1, C1, h1 = rgb_to_oklch(c1)
    L2, C2, h2 = rgb_to_oklch(c2)
    if min(C1, C2) < 0.025:
        # One of the colors is nearly neutral: lightness or chroma must differ.
        return abs(L1 - L2) >= 0.30 or abs(C1 - C2) >= 0.07
    if hue_distance(h1, h2) >= 25.0:
        return abs(L1 - L2) >= 0.05 or abs(C1 - C2) >= 0.03
    # Same hue: only a big lightness difference makes it clearly distinct.
    return abs(L1 - L2) >= 0.42


def accent_from_cluster(c: dict, bg: RGB) -> RGB:
    L = clamp(c["L"], 0.40, 0.84)
    C = c["C"]
    rgb = oklch_to_rgb(L, C, c["h"])
    if contrast_ratio(rgb, bg) < 3.0:
        rgb = raise_contrast(L, C, c["h"], bg, 3.0)
    return rgb


def choose_accent(clusters: list[dict], bg: RGB, bg_L: float) -> RGB:
    def score(c: dict) -> float:
        return (
            (c["C"] ** 1.1)
            * (c["weight"] ** 0.25)
            * (1.0 - 0.35 * abs(c["L"] - 0.62))
        )

    chromatic = [
        c for c in clusters if c["C"] >= 0.025 and 0.25 <= c["L"] <= 0.92
    ]
    pool = sorted(chromatic or clusters, key=score, reverse=True)
    for c in pool:
        candidate = accent_from_cluster(c, bg)
        if colors_are_distinct(candidate, bg):
            return candidate

    # No distinct chromatic cluster: try any image cluster (e.g. a light tint).
    for c in sorted(clusters, key=score, reverse=True):
        candidate = accent_from_cluster(c, bg)
        if colors_are_distinct(candidate, bg):
            return candidate

    # Last resort: a clearly lighter shade of the best source color.
    c = pool[0]
    L = clamp(bg_L + 0.52, 0.70, 0.95)
    return raise_contrast(L, clamp(c["C"], 0.06, 0.15), c["h"], bg, 3.0)


def blend_to_contrast(rgb: RGB, target: RGB, bg: RGB, minimum: float) -> RGB:
    if contrast_ratio(rgb, bg) >= minimum:
        return rgb
    for step in range(1, 21):
        candidate = mix_rgb(rgb, target, step / 20.0)
        if contrast_ratio(candidate, bg) >= minimum:
            return candidate
    return target


def shade_cluster(
    c: dict, bg: RGB, minimum_contrast: float, *, max_L: float = 0.92
) -> RGB:
    """Use the image color itself, adjusting its shade only when needed."""
    L = min(c["L"], max_L)
    C = c["C"]
    h = c["h"]
    rgb = oklch_to_rgb(L, C, h)
    if contrast_ratio(rgb, bg) < minimum_contrast:
        rgb = raise_contrast(L, C, h, bg, minimum_contrast)
    return rgb


def fill_wallpaper_ansi(
    clusters: list[dict], bg: RGB, accent: RGB, normal: dict[str, RGB]
) -> None:
    """Pick each ANSI slot from the image's own color clusters."""
    used_clusters: set[int] = set()
    for name, target_h in ANSI_HUE_TARGETS.items():
        candidates = [
            i for i in range(len(clusters)) if i not in used_clusters
        ] or list(range(len(clusters)))

        best_idx = candidates[0]
        best_score = -1.0
        for idx in candidates:
            c = clusters[idx]
            if c["C"] < 0.02:
                # Neutral clusters are only fallbacks for colored slots.
                compat = 0.03
            else:
                d = hue_distance(c["h"], target_h)
                compat = math.exp(-((d / 70.0) ** 2))
            score = (c["weight"] ** 0.30) * (c["C"] + 0.015) * compat
            if score > best_score:
                best_score = score
                best_idx = idx

        used_clusters.add(best_idx)
        normal[name] = shade_cluster(clusters[best_idx], bg, 4.5)


def fill_standard_ansi(
    clusters: list[dict], bg: RGB, accent: RGB, normal: dict[str, RGB]
) -> None:
    """Use the standard ANSI hues, tinted towards the image's colors."""
    accent_C_value = rgb_to_oklch(accent)[1]
    for name, target_h in ANSI_HUE_TARGETS.items():
        matched = None
        best_score = 0.0
        for c in clusters:
            if c["C"] < 0.035 or not (0.25 <= c["L"] <= 0.92):
                continue
            d = hue_distance(c["h"], target_h)
            if d > 20.0:
                continue
            score = (
                (c["weight"] ** 0.35)
                * (c["C"] + 0.02)
                * math.exp(-((d / 25.0) ** 2))
            )
            if score > best_score:
                best_score = score
                matched = c

        if matched is not None:
            hue = matched["h"]
            chroma = clamp(matched["C"], 0.075, 0.17)
        else:
            hue = target_h
            chroma = clamp(accent_C_value * 0.85, 0.075, 0.14)

        lightness = ANSI_BASE_LIGHTNESS[name]
        normal[name] = raise_contrast(lightness, chroma, hue, bg, 4.5)


def build_palette(
    clusters: list[dict], *, ansi_palette: bool = False
) -> dict[str, str]:
    # --- background: dark, dominant cluster with a subtle tint ---
    dark_candidates = [c for c in clusters if c["L"] < 0.5]
    if dark_candidates:
        bg_source = max(
            dark_candidates,
            key=lambda c: c["weight"] * (1.2 - c["L"]),
        )
    else:
        bg_source = min(clusters, key=lambda c: c["L"])

    bg_L = clamp(bg_source["L"], 0.18, 0.28)
    bg_C = min(bg_source["C"], 0.035)
    bg = oklch_to_rgb(bg_L, bg_C, bg_source["h"])

    # --- accent: vivid image color, distinct from the background ---
    accent = choose_accent(clusters, bg, bg_L)

    # --- foreground: light, slightly tinted image cluster ---
    light_candidates = [c for c in clusters if c["L"] >= 0.55]
    if light_candidates:
        fg_source = max(
            light_candidates,
            key=lambda c: c["weight"] * (0.4 + c["L"]),
        )
    else:
        fg_source = max(clusters, key=lambda c: c["L"] * (0.4 + c["weight"]))

    fg_L = clamp(fg_source["L"], 0.84, 0.92)
    fg_C = min(fg_source["C"], 0.03)
    fg_h = fg_source["h"]
    fg = raise_contrast(fg_L, fg_C, fg_h, bg, 7.0)

    # --- ANSI normal colors ---
    normal: dict[str, RGB] = {}
    normal["black"] = oklch_to_rgb(
        max(0.10, bg_L - 0.05), min(bg_C, 0.03), bg_source["h"]
    )
    normal["white"] = fg

    if ansi_palette:
        fill_standard_ansi(clusters, bg, accent, normal)
    else:
        fill_wallpaper_ansi(clusters, bg, accent, normal)

    # --- bright and dim ANSI variants (shades of the same image colors) ---
    bright: dict[str, RGB] = {}
    dim: dict[str, RGB] = {}
    for name, rgb in normal.items():
        if name == "black":
            bright[name] = mix_rgb(bg, fg, 0.32)
            dim[name] = mix_rgb(bg, normal[name], 0.5)
            continue
        if name == "white":
            bright[name] = mix_rgb(fg, (1.0, 1.0, 1.0), 0.45)
            dim[name] = mix_rgb(fg, bg, 0.35)
            continue
        L, C, h = rgb_to_oklch(rgb)
        bright[name] = oklch_to_rgb(min(0.96, L + 0.10), C, h)
        dim[name] = mix_rgb(rgb, bg, 0.45)

    # --- cursor and UI colors ---
    # Cursor is always a light neutral gray/white, never the accent color.
    cursor_L = clamp(fg_L + 0.04, 0.88, 0.95)
    cursor = oklch_to_rgb(cursor_L, 0.0, 0.0)
    cursor_text = (
        bg if contrast_ratio(bg, cursor) >= 4.5 else (0.0, 0.0, 0.0)
    )

    # DWM selection foreground: image light/dark shades, readable on accent.
    light_sel = blend_to_contrast(fg, (1.0, 1.0, 1.0), accent, 4.5)
    dark_sel = blend_to_contrast(normal["black"], (0.0, 0.0, 0.0), accent, 4.5)
    fg_sel = max(
        (light_sel, dark_sel),
        key=lambda c: contrast_ratio(c, accent),
    )

    # DWM border: a shade of the dominant image color.
    border_pool = [
        c for c in clusters if c["C"] >= 0.03 and c is not bg_source
    ] or [c for c in clusters if c is not bg_source] or list(clusters)
    border_source = max(
        border_pool,
        key=lambda c: (c["weight"] ** 0.4) * (c["C"] + 0.03),
    )
    border_L = clamp(border_source["L"], bg_L + 0.12, 0.52)
    border_C = min(border_source["C"], 0.14)
    border = oklch_to_rgb(border_L, border_C, border_source["h"])
    if contrast_ratio(border, bg) < 1.5:
        border = raise_contrast(
            border_L, border_C, border_source["h"], bg, 1.5)

    bright_fg = mix_rgb(fg, (1.0, 1.0, 1.0), 0.35)
    dim_fg = mix_rgb(fg, bg, 0.25)

    return {
        "image_bg": rgb_to_hex(bg),
        "image_fg": rgb_to_hex(fg),
        "accent": rgb_to_hex(accent),
        "cursor": rgb_to_hex(cursor),
        "cursor_text": rgb_to_hex(cursor_text),
        "dim_foreground": rgb_to_hex(dim_fg),
        "bright_foreground": rgb_to_hex(bright_fg),
        "border": rgb_to_hex(border),
        "fg_sel": rgb_to_hex(fg_sel),
        **{f"normal_{k}": rgb_to_hex(v) for k, v in normal.items()},
        **{f"bright_{k}": rgb_to_hex(v) for k, v in bright.items()},
        **{f"dim_{k}": rgb_to_hex(v) for k, v in dim.items()},
    }


def extract_palette(image: Path, *, ansi_palette: bool = False) -> dict[str, str]:
    pixels = load_pixels(image)
    clusters = kmeans(pixels, k=16)
    return build_palette(clusters, ansi_palette=ansi_palette)


# --- WRITERS ---

def write_atomic(path: Path, content: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        if mode is not None:
            os.chmod(tmp_path, mode)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            tmp_path.unlink()
        except FileNotFoundError:
            pass
        raise


def render_alacritty_theme(p: dict[str, str]) -> str:
    def section(name: str) -> str:
        return (
            f"[colors.{name}]\n"
            f"black   = '{p[f'{name}_black']}'\n"
            f"red     = '{p[f'{name}_red']}'\n"
            f"green   = '{p[f'{name}_green']}'\n"
            f"yellow  = '{p[f'{name}_yellow']}'\n"
            f"blue    = '{p[f'{name}_blue']}'\n"
            f"magenta = '{p[f'{name}_magenta']}'\n"
            f"cyan    = '{p[f'{name}_cyan']}'\n"
            f"white   = '{p[f'{name}_white']}'\n"
        )

    return (
        "# Default colors\n"
        "[colors.primary]\n"
        f"background = '{p['image_bg']}'\n"
        f"foreground = '{p['image_fg']}'\n\n"
        f"dim_foreground    = '{p['dim_foreground']}'\n"
        f"bright_foreground = '{p['bright_foreground']}'\n\n"
        "# Cursor colors\n"
        "[colors.cursor]\n"
        f"text   = '{p['cursor_text']}'\n"
        f"cursor = '{p['cursor']}'\n\n"
        "# Normal colors\n"
        + section("normal")
        + "\n# Bright colors\n"
        + section("bright")
        + "\n# Dim colors\n"
        + section("dim")
    )


def write_alacritty(p: dict[str, str]) -> None:
    config_dir = Path.home() / ".config" / "alacritty"
    themes_dir = config_dir / "themes"
    dynamic = themes_dir / "dynamic.toml"
    link = config_dir / "theme.toml"

    write_atomic(dynamic, render_alacritty_theme(p), mode=0o600)

    # Recreate theme.toml as a relative symlink to themes/dynamic.toml.
    config_dir.mkdir(parents=True, exist_ok=True)
    tmp_link = config_dir / f".theme.toml.tmp.{os.getpid()}"
    try:
        tmp_link.unlink(missing_ok=True)
        os.symlink("themes/dynamic.toml", tmp_link)
        os.replace(tmp_link, link)
    except BaseException:
        tmp_link.unlink(missing_ok=True)
        raise


def lighten_below(
    color: RGB, ceiling: RGB, *, delta: float = 0.12, floor_L: float = 0.80
) -> RGB:
    """Lighten `color` in OKLCH while keeping it strictly below `ceiling`."""
    L, C, h = rgb_to_oklch(color)
    Lc, _, _ = rgb_to_oklch(ceiling)
    target_L = min(max(L + delta, floor_L), Lc - 0.025)
    # If the color is already above the allowed ceiling, bring it just below.
    if target_L <= L:
        target_L = max(0.0, Lc - 0.025)
    candidate = oklch_to_rgb(max(0.0, target_L), C, h)

    # Hue affects luminance: make sure it is not lighter than the ceiling.
    ceiling_lum = relative_luminance(ceiling) * 0.98
    if relative_luminance(candidate) > ceiling_lum:
        lo, hi = 0.0, max(0.0, target_L)
        for _ in range(24):
            mid = (lo + hi) / 2.0
            if relative_luminance(oklch_to_rgb(mid, C, h)) <= ceiling_lum:
                lo = mid
            else:
                hi = mid
        candidate = oklch_to_rgb(lo, C, h)
    return candidate


def write_statusbar_theme(p: dict[str, str]) -> None:
    theme_path = Path.home() / ".local" / "bin" / "statusbar" / "theme.sh"
    if not theme_path.is_file():
        raise FileNotFoundError(f"statusbar theme not found: {theme_path}")

    original = theme_path.read_text(encoding="utf-8")
    color7 = rgb_to_hex(
        lighten_below(
            hex_to_rgb(p["normal_cyan"]),
            hex_to_rgb(p["normal_white"]),
        )
    )
    colors = {
        1: p["normal_black"],
        2: p["normal_red"],
        3: p["normal_green"],
        4: p["normal_yellow"],
        5: p["normal_blue"],
        6: p["normal_magenta"],
        7: color7,
        8: p["normal_white"],
    }
    seen = {n: 0 for n in colors}

    pattern = re.compile(r"(readonly\s+COLOR([1-8])=)'#[0-9A-Fa-f]{6}'")

    def repl(match: re.Match[str]) -> str:
        number = int(match.group(2))
        seen[number] += 1
        return f"{match.group(1)}'{colors[number]}'"

    updated = pattern.sub(repl, original)
    missing = [str(n) for n, count in seen.items() if count != 1]
    if missing:
        raise ValueError(
            f"unexpected theme.sh format: COLOR{
                ', COLOR'.join(missing)} not updated exactly once"
        )

    mode = theme_path.stat().st_mode & 0o777
    write_atomic(theme_path, updated, mode=mode)


def shell_arg_for_home(path: Path) -> str:
    home = Path.home().resolve()
    try:
        rel = path.resolve().relative_to(home)
    except ValueError:
        return shlex.quote(str(path))
    if not rel.parts:
        return '"$HOME"'
    escaped = (
        rel.as_posix()
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "\\$")
        .replace("`", "\\`")
    )
    return f'"$HOME/{escaped}"'


def write_fehbg(image: Path) -> None:
    fehbg = Path.home() / ".fehbg"
    content = (
        "#!/bin/sh\n"
        f"feh --no-fehbg --bg-fill {shell_arg_for_home(image)}\n"
    )
    write_atomic(fehbg, content, mode=0o700)


# --- DWM BUILD / INSTALL ---

CONFIG_MACRO_COLOR_RE = re.compile(
    r'(#define\s+(?P<name>'
    r'BG_COLOR|BORDER_COLOR|FG_SEL_COLOR|FG_COLOR|ACCENT_COLOR|LT_SYM_COLOR'
    r')\s+")#[0-9A-Fa-f]{6}(")'
)

CONFIG_MACRO_PALETTE_KEYS = {
    "BG_COLOR": "image_bg",
    "BORDER_COLOR": "border",
    "FG_COLOR": "image_fg",
    "FG_SEL_COLOR": "fg_sel",
    "ACCENT_COLOR": "accent",
    "LT_SYM_COLOR": "normal_magenta",
}

DWM_PATCH_SUBDIR = Path("patches") / "dwm" / "dwm-flexipatch"
DWM_PATCH_FILES = ("my-patches.diff", "patches.h.diff", "config.h")


def recolor_dwm_config(config_path: Path, p: dict[str, str]) -> None:
    source = config_path.read_text(encoding="utf-8")

    macro_seen = {name: 0 for name in CONFIG_MACRO_PALETTE_KEYS}

    def macro_repl(match: re.Match[str]) -> str:
        name = match.group("name")
        macro_seen[name] += 1
        color = p[CONFIG_MACRO_PALETTE_KEYS[name]]
        return f"{match.group(1)}{color}{match.group(3)}"

    updated = CONFIG_MACRO_COLOR_RE.sub(macro_repl, source)
    if not all(count == 1 for count in macro_seen.values()):
        raise ValueError(
            "unexpected dwm config.h format: color macros "
            + ", ".join(CONFIG_MACRO_PALETTE_KEYS)
            + " must be defined exactly once"
        )

    config_path.write_text(updated, encoding="utf-8")


def find_local_dwm_patch_dir() -> Path | None:
    """Find dotfiles/patches/dwm/dwm-flexipatch relative to this script."""
    for parent in Path(__file__).resolve().parents:
        patch_dir = parent / DWM_PATCH_SUBDIR
        if all((patch_dir / name).is_file() for name in DWM_PATCH_FILES):
            return patch_dir
    return None


def run(cmd: list[str], cwd: Path | None = None, *, verbose: bool = False) -> None:
    if verbose:
        where = f" (in {cwd})" if cwd else ""
        print(f"  $ {' '.join(shlex.quote(c)
              for c in cmd)}{where}", flush=True)
    try:
        subprocess.run(cmd, cwd=cwd, check=True)
    except FileNotFoundError:
        raise RuntimeError(f"required command not found: {cmd[0]}") from None
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f"command failed with exit code {exc.returncode}: {' '.join(cmd)}"
        ) from None


def build_and_install_dwm(
    workdir: Path,
    palette: dict[str, str],
    *,
    verbose: bool,
    keep_temp: bool,
) -> None:
    dwm_dir = workdir / "dwm-flexipatch"

    patch_dir = find_local_dwm_patch_dir()
    if patch_dir is not None:
        print(f"[dwm] using local patch files: {patch_dir}", flush=True)
    else:
        print(
            "[dwm] local dwm patch files not found; "
            "cloning dotfiles from GitHub...",
            flush=True,
        )

    print("[dwm] cloning dwm-flexipatch from GitHub...", flush=True)
    run(["git", "clone", "--depth", "1", "--quiet",
        DWM_REPO, str(dwm_dir)], verbose=verbose)

    if patch_dir is None:
        dotfiles_dir = workdir / "dotfiles"
        run(["git", "clone", "--depth", "1", "--quiet",
            DOTFILES_REPO, str(dotfiles_dir)], verbose=verbose)
        patch_dir = dotfiles_dir / DWM_PATCH_SUBDIR
        for name in DWM_PATCH_FILES:
            required = patch_dir / name
            if not required.is_file():
                raise FileNotFoundError(
                    f"missing in dotfiles repo: {required}"
                )

    print("[dwm] patching dwm-flexipatch...", flush=True)
    run(
        ["patch", "--batch", "-p1", "-i", str(patch_dir / "my-patches.diff")],
        cwd=dwm_dir,
        verbose=verbose,
    )
    shutil.copyfile(dwm_dir / "patches.def.h", dwm_dir / "patches.h")
    run(
        ["patch", "--batch", "-p1", "-i", str(patch_dir / "patches.h.diff")],
        cwd=dwm_dir,
        verbose=verbose,
    )
    shutil.copyfile(patch_dir / "config.h", dwm_dir / "config.h")
    recolor_dwm_config(dwm_dir / "config.h", palette)

    print("[dwm] building...", flush=True)
    jobs = os.cpu_count() or 1
    run(["make", f"-j{jobs}"], cwd=dwm_dir, verbose=verbose)

    print("[dwm] installing (sudo make install)...", flush=True)
    run(["sudo", "make", "install"], cwd=dwm_dir, verbose=verbose)
    if keep_temp:
        print(f"[dwm] build tree left at: {dwm_dir}", flush=True)


# --- CLI ---

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate a color theme from an image, update alacritty/statusbar/"
            "~/.fehbg, and rebuild/install dwm with matching colors."
        )
    )
    parser.add_argument("image", type=Path, help="path to the wallpaper image")
    parser.add_argument(
        "-a", "--ansi-palette",
        action="store_true",
        help=(
            "use standard ANSI hues tinted towards the wallpaper instead of "
            "taking every color directly from the image palette"
        ),
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true", help="show commands"
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="keep the temporary dwm build tree for debugging",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    image = args.image.expanduser().resolve()
    if not image.is_file():
        print(f"error: image not found: {image}", file=sys.stderr)
        return 1

    print(f"[palette] extracting colors from {image}...", flush=True)
    try:
        palette = extract_palette(image, ansi_palette=args.ansi_palette)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        print(f"error: cannot read image: {exc}", file=sys.stderr)
        return 1

    try:
        if args.keep_temp:
            workdir = Path(tempfile.mkdtemp(prefix="dwm-theme-"))
            build_and_install_dwm(
                workdir, palette, verbose=args.verbose, keep_temp=True
            )
        else:
            with tempfile.TemporaryDirectory(prefix="dwm-theme-") as tmp:
                build_and_install_dwm(
                    Path(tmp), palette, verbose=args.verbose, keep_temp=False
                )

        write_alacritty(palette)
        write_statusbar_theme(palette)
        write_fehbg(image)
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print("\n[done] palette:")
    for label in ("image_bg", "image_fg", "accent", "border", "fg_sel"):
        print(f"  {label:<12} {palette[label]}")
    print(
        "\nUpdated: ~/.config/alacritty/themes/dynamic.toml, "
        "~/.config/alacritty/theme.toml, ~/.local/bin/statusbar/theme.sh, "
        "~/.fehbg, /usr/local/bin/dwm"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
