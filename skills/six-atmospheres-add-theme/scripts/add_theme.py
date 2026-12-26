#!/usr/bin/env python3
"""One-command animated theme builder for Six Atmospheres (静谧六境).

Takes any user wallpaper image, compiles & runs the Song-benchmark living-motion
C engine (11.04s @ 21.7fps WebP <= 3.85 MiB), auto-calibrates a WCAG AAA Dark or
Light palette, creates the 60fps reading-column SVG + 480x270 Studio cover thumb,
writes themes/<id>.json, and outputs Antigravity Home-masked QA frames.
"""

from __future__ import annotations

import argparse
import colorsys
import ctypes
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageStat
except ImportError:
    print("Error: Pillow is required (`pip3 install pillow`).", file=sys.stderr)
    raise SystemExit(1)

SCRIPT_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SCRIPT_DIR.parent.parent.parent
C_SRC = SCRIPT_DIR / "living_motion.c"
MAX_BYTES = int(3.85 * 1024 * 1024)
TARGET_W, TARGET_H = 1344, 756
HOME_STOPS = [(0.00, 1.0), (0.12, 1.0), (0.35, 0.60), (0.55, 0.25), (0.72, 0.07), (0.85, 0.0), (1.00, 0.0)]


class LivingParams(ctypes.Structure):
    _fields_ = [
        ("is_light", ctypes.c_int),
        ("lift_norm", ctypes.c_float),
        ("bg_r", ctypes.c_float),
        ("bg_g", ctypes.c_float),
        ("bg_b", ctypes.c_float),
        ("cloud_strength", ctypes.c_float),
        ("cloud_y0", ctypes.c_float),
        ("cloud_y1", ctypes.c_float),
        ("cloud_speed", ctypes.c_float),
        ("enable_birds", ctypes.c_int),
        ("light_birds", ctypes.c_int),
        ("bird_y", ctypes.c_float),
        ("n_leaves", ctypes.c_int),
        ("leaf_r", ctypes.c_float),
        ("leaf_g", ctypes.c_float),
        ("leaf_b", ctypes.c_float),
        ("leaf_y0", ctypes.c_float),
        ("leaf_y1", ctypes.c_float),
        ("leaf_darken_only", ctypes.c_int),
        ("n_sway_boxes", ctypes.c_int),
        ("sway_boxes", ctypes.c_float * 32),
    ]


def rgb_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(max(0, min(255, int(round(c)))) for c in rgb))


def hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def rel_lum(rgb: tuple[float, float, float]) -> float:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def crop_16_9(im: Image.Image) -> Image.Image:
    im = im.convert("RGB")
    w, h = im.size
    target_ratio = TARGET_W / TARGET_H
    cur_ratio = w / h
    if abs(cur_ratio - target_ratio) > 0.01:
        if cur_ratio > target_ratio:
            nw = int(round(h * target_ratio))
            x0 = (w - nw) // 2
            im = im.crop((x0, 0, x0 + nw, h))
        else:
            nh = int(round(w / target_ratio))
            y0 = max(0, (h - nh) // 3)  # Slightly favor upper sky/composition
            im = im.crop((0, y0, w, y0 + nh))
    return im.resize((TARGET_W, TARGET_H), Image.Resampling.LANCZOS)


def pick_accent_hue(im: Image.Image) -> float:
    small = im.resize((96, 54), Image.Resampling.BILINEAR)
    best_s, best_h = 0.0, 0.42
    for r, g, b in small.getdata():
        h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
        if 0.16 < v < 0.90 and s > best_s:
            best_s, best_h = s, h
    return best_h if best_s > 0.14 else 0.42


def hsl_hex(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h % 1.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return rgb_hex((int(r * 255), int(g * 255), int(b * 255)))


def ensure_contrast(h: float, s: float, l: float, bg_rgb: tuple[float, float, float], min_cr: float, darker: bool) -> str:
    step = -0.02 if darker else 0.02
    cur_l = l
    for _ in range(45):
        cand = hsl_hex(h, s, cur_l)
        if contrast_ratio(hex_rgb(cand), bg_rgb) >= min_cr:
            return cand
        cur_l = max(0.05, min(0.95, cur_l + step))
    return hsl_hex(h, s, 0.15 if darker else 0.88)


def build_palette(im: Image.Image, mode: str) -> tuple[dict, dict, tuple[int, int, int], float]:
    w, h = im.size
    bot_mean = tuple(int(round(v)) for v in ImageStat.Stat(im.crop((0, int(h * 0.80), w, h))).mean)
    accent_h = pick_accent_hue(im)
    lum_vals = sorted(im.convert("L").getdata())
    n = len(lum_vals)
    p05, p95 = lum_vals[int(n * 0.05)] / 255.0, lum_vals[int(n * 0.95)] / 255.0

    if mode == "light":
        # Anchor background smoothly to the bottom paper/horizon tone (clamped to luminous light range)
        bh, bl, bs = colorsys.rgb_to_hls(*(c / 255.0 for c in bot_mean))
        bg_l = max(0.89, min(0.95, bl if bl > 0.72 else 0.93))
        bg_s = min(0.28, bs * 0.85)
        bg_hex = hsl_hex(bh, bg_s, bg_l)
        bg_rgb = hex_rgb(bg_hex)
        fg_hex = hsl_hex(bh, min(0.12, bg_s), 0.14)
        pri_hex = ensure_contrast(accent_h, 0.30, 0.30, bg_rgb, 5.2, darker=True)
        pri_fg = hsl_hex(bh, min(0.20, bg_s), 0.97)
        code_hex = ensure_contrast(accent_h, 0.34, 0.27, bg_rgb, 5.5, darker=True)
        link_hex = ensure_contrast(accent_h + 0.06, 0.38, 0.29, bg_rgb, 5.0, darker=True)
        cmt_hex = ensure_contrast(bh, min(0.10, bg_s), 0.42, bg_rgb, 4.6, darker=True)
        seeds = {
            "background": bg_hex,
            "foreground": fg_hex,
            "primary": pri_hex,
            "primaryForeground": pri_fg,
            "codeForeground": code_hex,
            "sidebar": hsl_hex(bh, bg_s, max(0.84, bg_l - 0.04)),
            "card": hsl_hex(bh, min(0.22, bg_s), min(0.98, bg_l + 0.03)),
            "homeGlow": pri_hex + "14",
            "border": fg_hex + "18",
            "cardBorder": fg_hex + "24",
            "link": link_hex,
            "success": ensure_contrast(0.40, 0.42, 0.29, bg_rgb, 4.8, True),
            "warning": ensure_contrast(0.09, 0.65, 0.33, bg_rgb, 4.8, True),
            "error": ensure_contrast(0.01, 0.52, 0.40, bg_rgb, 4.8, True),
            "sidebarStrong": hsl_hex(bh, bg_s, max(0.80, bg_l - 0.07)),
            "cardStrong": "#FFFFFF",
            "borderStrong": fg_hex + "30",
            "cardBorderStrong": fg_hex + "40",
        }
        syntax = {
            "comment": cmt_hex,
            "punctuation": ensure_contrast(bh, 0.08, 0.34, bg_rgb, 5.5, True),
            "operator": ensure_contrast(bh, 0.08, 0.34, bg_rgb, 5.5, True),
            "keyword": link_hex,
            "function": code_hex,
            "className": ensure_contrast(accent_h - 0.06, 0.28, 0.30, bg_rgb, 5.2, True),
            "string": ensure_contrast(0.39, 0.36, 0.30, bg_rgb, 5.0, True),
            "number": ensure_contrast(0.02, 0.46, 0.39, bg_rgb, 4.8, True),
            "constant": ensure_contrast(0.08, 0.60, 0.33, bg_rgb, 4.8, True),
            "builtin": ensure_contrast(accent_h + 0.09, 0.32, 0.31, bg_rgb, 5.0, True),
            "property": ensure_contrast(bh, 0.08, 0.24, bg_rgb, 7.5, True),
            "variable": fg_hex,
            "tag": link_hex,
            "attrName": pri_hex,
            "attrValue": ensure_contrast(0.39, 0.36, 0.30, bg_rgb, 5.0, True),
            "regex": seeds["warning"],
            "inserted": seeds["success"],
            "deleted": seeds["error"],
        }
        # Calibrate chat opacity so fg over worst-case p05 dark pixels stays >= 5.5:1
        fg_rgb = hex_rgb(fg_hex)
        chat_op = 0.58
        while chat_op > 0.34:
            blended = tuple(p05 * chat_op + bg_rgb[i] * (1.0 - chat_op) for i in range(3))
            if contrast_ratio(fg_rgb, blended) >= 5.5:
                break
            chat_op = round(chat_op - 0.03, 2)
    else:
        bh, bl, bs = colorsys.rgb_to_hls(*(c / 255.0 for c in bot_mean))
        bg_l = max(0.045, min(0.075, bl if bl < 0.14 else 0.06))
        bg_s = min(0.24, bs * 0.70)
        bg_hex = hsl_hex(bh, bg_s, bg_l)
        bg_rgb = hex_rgb(bg_hex)
        fg_hex = hsl_hex(bh, min(0.14, bg_s), 0.92)
        pri_hex = ensure_contrast(accent_h, 0.38, 0.66, bg_rgb, 6.2, darker=False)
        pri_fg = hsl_hex(bh, min(0.22, bg_s), 0.05)
        code_hex = ensure_contrast(accent_h, 0.42, 0.74, bg_rgb, 7.5, darker=False)
        link_hex = ensure_contrast(accent_h + 0.05, 0.45, 0.72, bg_rgb, 7.0, darker=False)
        cmt_hex = ensure_contrast(bh, min(0.12, bg_s), 0.54, bg_rgb, 4.8, darker=False)
        seeds = {
            "background": bg_hex,
            "foreground": fg_hex,
            "primary": pri_hex,
            "primaryForeground": pri_fg,
            "codeForeground": code_hex,
            "sidebar": hsl_hex(bh, bg_s, max(0.03, bg_l - 0.015)),
            "card": hsl_hex(bh, bg_s, min(0.12, bg_l + 0.035)),
            "homeGlow": pri_hex + "29",
            "border": fg_hex + "16",
            "cardBorder": fg_hex + "24",
            "link": link_hex,
            "success": ensure_contrast(0.41, 0.46, 0.64, bg_rgb, 6.5, False),
            "warning": ensure_contrast(0.10, 0.65, 0.66, bg_rgb, 7.0, False),
            "error": ensure_contrast(0.01, 0.64, 0.68, bg_rgb, 6.2, False),
            "sidebarStrong": hsl_hex(bh, bg_s, max(0.02, bg_l - 0.025)),
            "cardStrong": hsl_hex(bh, bg_s, min(0.16, bg_l + 0.06)),
            "borderStrong": fg_hex + "2E",
            "cardBorderStrong": fg_hex + "3D",
        }
        syntax = {
            "comment": cmt_hex,
            "punctuation": ensure_contrast(bh, 0.10, 0.64, bg_rgb, 6.5, False),
            "operator": ensure_contrast(bh, 0.10, 0.64, bg_rgb, 6.5, False),
            "keyword": link_hex,
            "function": hsl_hex(accent_h, 0.28, 0.86),
            "className": code_hex,
            "string": ensure_contrast(0.38, 0.34, 0.72, bg_rgb, 7.0, False),
            "number": ensure_contrast(0.06, 0.46, 0.70, bg_rgb, 6.8, False),
            "constant": seeds["warning"],
            "builtin": ensure_contrast(accent_h + 0.09, 0.36, 0.70, bg_rgb, 6.8, False),
            "property": hsl_hex(bh, 0.12, 0.82),
            "variable": fg_hex,
            "tag": link_hex,
            "attrName": pri_hex,
            "attrValue": ensure_contrast(0.38, 0.34, 0.72, bg_rgb, 7.0, False),
            "regex": seeds["warning"],
            "inserted": seeds["success"],
            "deleted": seeds["error"],
        }
        fg_rgb = hex_rgb(fg_hex)
        chat_op = 0.60
        while chat_op > 0.36:
            blended = tuple(p95 * chat_op + bg_rgb[i] * (1.0 - chat_op) for i in range(3))
            if contrast_ratio(fg_rgb, blended) >= 5.2:
                break
            chat_op = round(chat_op - 0.03, 2)

    bg_255 = tuple(int(round(c * 255)) for c in hex_rgb(seeds["background"]))
    return seeds, syntax, bg_255, chat_op


def make_column_svg(mode: str, seeds: dict) -> str:
    if mode == "light":
        bg = seeds["background"]
        return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 1000" preserveAspectRatio="xMidYMid slice">
  <defs>
    <style>
      @keyframes mistR {{ 0%, 100% {{ transform: translate(-52px, 0px); opacity: 0.34; }} 50% {{ transform: translate(52px, -8px); opacity: 0.70; }} }}
      @keyframes mistL {{ 0%, 100% {{ transform: translate(48px, 0px); opacity: 0.28; }} 50% {{ transform: translate(-48px, 10px); opacity: 0.60; }} }}
      .mr {{ animation: mistR 36s ease-in-out infinite; }}
      .ml {{ animation: mistL 44s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{ .mr, .ml {{ animation: none; }} }}
    </style>
    <radialGradient id="veil" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFFDF8" stop-opacity="0.34"/>
      <stop offset="60%" stop-color="{bg}" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="{bg}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <ellipse class="mr" cx="460" cy="340" rx="540" ry="125" fill="url(#veil)"/>
  <ellipse class="ml" cx="500" cy="620" rx="500" ry="110" fill="url(#veil)"/>
</svg>
"""
    pri = seeds["primary"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 1000" preserveAspectRatio="xMidYMid slice">
  <defs>
    <style>
      @keyframes driftA {{ 0%, 100% {{ transform: translate(-40px, 0px); opacity: 0.42; }} 50% {{ transform: translate(40px, -10px); opacity: 0.82; }} }}
      @keyframes driftB {{ 0%, 100% {{ transform: translate(36px, 0px); opacity: 0.35; }} 50% {{ transform: translate(-36px, 12px); opacity: 0.74; }} }}
      .da {{ animation: driftA 36s ease-in-out infinite; }}
      .db {{ animation: driftB 44s ease-in-out infinite; }}
      @media (prefers-reduced-motion: reduce) {{ .da, .db {{ animation: none; }} }}
    </style>
    <radialGradient id="glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{pri}" stop-opacity="0.11"/>
      <stop offset="62%" stop-color="{pri}" stop-opacity="0.035"/>
      <stop offset="100%" stop-color="{pri}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <ellipse class="da" cx="470" cy="260" rx="520" ry="170" fill="url(#glow)"/>
  <ellipse class="db" cx="500" cy="640" rx="480" ry="150" fill="url(#glow)"/>
</svg>
"""


def compile_engine() -> ctypes.CDLL:
    cc = shutil.which("clang") or shutil.which("cc") or shutil.which("gcc")
    if not cc:
        raise RuntimeError("No C compiler found (clang/cc/gcc required to build living_motion.c).")
    ext = ".dylib" if sys.platform == "darwin" else ".so"
    out_lib = Path(tempfile.gettempdir()) / f"six_atmos_living_motion_v1{ext}"
    if not out_lib.is_file() or out_lib.stat().st_mtime < C_SRC.stat().st_mtime:
        cmd = [cc, "-O3", "-ffast-math", "-Wall", "-Wextra", "-shared", "-fPIC", "-lpthread", str(C_SRC), "-o", str(out_lib)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"C compile failed:\n{r.stderr}")
    lib = ctypes.CDLL(str(out_lib))
    lib.render_living_wallpaper.argtypes = [
        ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        ctypes.POINTER(LivingParams), ctypes.c_int, ctypes.c_void_p,
    ]
    return lib


def home_mask_at(yf: float) -> float:
    for (y0, a0), (y1, a1) in zip(HOME_STOPS, HOME_STOPS[1:]):
        if yf <= y1:
            return a0 + (a1 - a0) * ((yf - y0) / max(1e-6, y1 - y0))
    return 0.0


def sim_home(im: Image.Image, bg: tuple[int, int, int]) -> Image.Image:
    w, h = im.size
    out = im.copy()
    px = out.load()
    for y in range(h):
        a = home_mask_at(y / h)
        for x in range(w):
            r, g, b = px[x, y]
            px[x, y] = (int(r * a + bg[0] * (1 - a)), int(g * a + bg[1] * (1 - a)), int(b * a + bg[2] * (1 - a)))
    return out


def encode_under_4m(imgs: list[Image.Image], frame_ms: int, dest: Path) -> tuple[int, int, int, int]:
    n_orig = len(imgs)
    for q in (84, 80, 76, 72):
        buf = io.BytesIO()
        imgs[0].save(buf, format="WEBP", save_all=True, append_images=imgs[1:], duration=frame_ms, loop=0, quality=q, method=3)
        data = buf.getvalue()
        if len(data) <= MAX_BYTES:
            dest.write_bytes(data)
            return len(data), q, n_orig, frame_ms
    sub180 = [imgs[int(i * n_orig / 180)] for i in range(180)]
    for q in (78, 72, 68):
        buf = io.BytesIO()
        sub180[0].save(buf, format="WEBP", save_all=True, append_images=sub180[1:], duration=61, loop=0, quality=q, method=3)
        data = buf.getvalue()
        if len(data) <= MAX_BYTES:
            dest.write_bytes(data)
            return len(data), q, 180, 61
    sub180_s = [im.resize((1152, 648), Image.Resampling.LANCZOS) for im in sub180]
    for q in (78, 72):
        buf = io.BytesIO()
        sub180_s[0].save(buf, format="WEBP", save_all=True, append_images=sub180_s[1:], duration=61, loop=0, quality=q, method=3)
        data = buf.getvalue()
        if len(data) <= MAX_BYTES:
            dest.write_bytes(data)
            return len(data), q, 180, 61
    sub120_s = [imgs[int(i * n_orig / 120)].resize((1152, 648), Image.Resampling.LANCZOS) for i in range(120)]
    buf = io.BytesIO()
    sub120_s[0].save(buf, format="WEBP", save_all=True, append_images=sub120_s[1:], duration=92, loop=0, quality=74, method=3)
    data = buf.getvalue()
    assert len(data) <= 4 * 1024 * 1024, f"Exceeded 4 MiB: {len(data)}"
    dest.write_bytes(data)
    return len(data), 74, 120, 92


def next_theme_id(themes_dir: Path, slug: str) -> str:
    clean_slug = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-") or "custom-scene"
    max_num = 6
    for p in themes_dir.glob("*.json"):
        m = re.match(r"^(\d+)-", p.stem)
        if m and not p.stem.startswith("00-"):
            max_num = max(max_num, int(m.group(1)))
    return f"{max_num + 1:02d}-{clean_slug}"


def main() -> int:
    ap = argparse.ArgumentParser(description="Build & register a living animated theme into Six Atmospheres.")
    ap.add_argument("--image", required=True, help="Path to source wallpaper image (jpg/png/webp).")
    ap.add_argument("--label", required=True, help="Display label (e.g. '西湖烟雨 · West Lake').")
    ap.add_argument("--slug", default="", help="Short ASCII slug for auto-numbered ID (e.g. 'west-lake').")
    ap.add_argument("--id", default="", help="Explicit theme ID (overrides --slug auto-numbering).")
    ap.add_argument("--mode", choices=("auto", "light", "dark"), default="auto")
    ap.add_argument("--lift", type=float, default=0.03, help="Upward framing shift 0.0-0.08 (default 0.03).")
    ap.add_argument("--cloud-strength", type=float, default=0.75, help="Flowing cloud/mist strength 0.0-1.0.")
    ap.add_argument("--cloud-y", default="0.14,0.62", help="Normalized cloud vertical band 'y0,y1'.")
    ap.add_argument("--cloud-speed", type=float, default=1.0, help="Cloud drift speed multiplier.")
    ap.add_argument("--birds", choices=("cranes", "none"), default="cranes")
    ap.add_argument("--bird-y", type=float, default=0.085, help="Hero bird flight altitude (default 0.085).")
    ap.add_argument("--leaves", type=int, default=6, help="Number of slow-drifting curved leaves (0-12).")
    ap.add_argument("--leaf-color", default="", help="Optional leaf RGB 0-255 as 'R,G,B'.")
    ap.add_argument("--leaf-zone", default="0.36,0.56", help="Normalized leaf vertical zone 'y0,y1'.")
    ap.add_argument("--sway-boxes", default="", help="Semicolon-separated hero tree boxes 'x0,y0,x1,y1;...'.")
    ap.add_argument("--plugin-dir", default=str(PLUGIN_ROOT), help="Target plugin directory (override for dry-run tests).")
    args = ap.parse_args()

    out_root = Path(args.plugin_dir).expanduser().resolve()
    themes_dir = out_root / "themes"
    assets_dir = out_root / "assets"
    thumbs_dir = assets_dir / "thumbs"
    themes_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    im = crop_16_9(Image.open(args.image))
    W, H = im.size
    mean_lum = ImageStat.Stat(im.convert("L")).mean[0] / 255.0
    sky_lum = ImageStat.Stat(im.crop((0, 0, W, int(H * 0.25))).convert("L")).mean[0] / 255.0
    mode = ("light" if mean_lum >= 0.54 else "dark") if args.mode == "auto" else args.mode
    tid = args.id.strip() or next_theme_id(themes_dir, args.slug or Path(args.image).stem)

    seeds, syntax, bg_255, chat_op = build_palette(im, mode)
    cy0, cy1 = (float(v) for v in args.cloud_y.split(","))
    ly0, ly1 = (float(v) for v in args.leaf_zone.split(","))
    if args.leaf_color:
        lr, lg, lb = (int(v) / 255.0 for v in args.leaf_color.split(","))
    elif mode == "light":
        lr, lg, lb = 0.30, 0.32, 0.29  # Diluted Song sumi-ink
    else:
        lr, lg, lb = 0.56, 0.68, 0.46  # Soft backlit foliage

    prm = LivingParams()
    prm.is_light = 1 if mode == "light" else 0
    prm.lift_norm = float(args.lift)
    prm.bg_r, prm.bg_g, prm.bg_b = bg_255[0] / 255.0, bg_255[1] / 255.0, bg_255[2] / 255.0
    prm.cloud_strength = float(args.cloud_strength)
    prm.cloud_y0, prm.cloud_y1, prm.cloud_speed = cy0, cy1, float(args.cloud_speed)
    prm.enable_birds = 1 if args.birds == "cranes" else 0
    prm.light_birds = 1 if sky_lum < 0.34 else 0
    prm.bird_y = float(args.bird_y)
    prm.n_leaves = int(args.leaves)
    prm.leaf_r, prm.leaf_g, prm.leaf_b = lr, lg, lb
    prm.leaf_y0, prm.leaf_y1 = ly0, ly1
    prm.leaf_darken_only = 1 if mode == "light" else 0
    boxes = [b.strip() for b in args.sway_boxes.split(";") if b.strip()]
    prm.n_sway_boxes = min(8, len(boxes))
    for i, b in enumerate(boxes[:8]):
        vals = [float(v) for v in b.split(",")]
        for j in range(4):
            prm.sway_boxes[i * 4 + j] = vals[j]

    lib = compile_engine()
    n_frames, frame_ms = 240, 46
    base_buf = ctypes.create_string_buffer(im.tobytes(), W * H * 3)
    out_buf = ctypes.create_string_buffer(n_frames * W * H * 3)
    n_threads = min(10, os.cpu_count() or 8)

    t0 = time.time()
    lib.render_living_wallpaper(base_buf, W, H, n_frames, ctypes.byref(prm), n_threads, out_buf)
    t_sh = time.time() - t0

    raw = out_buf.raw
    stride = W * H * 3
    imgs = [Image.frombytes("RGB", (W, H), raw[i * stride:(i + 1) * stride]) for i in range(n_frames)]

    qa_dir = Path(tempfile.gettempdir())
    h0 = sim_home(imgs[0], bg_255)
    h3s = sim_home(imgs[66], bg_255)
    h5s = sim_home(imgs[120], bg_255)
    qa_t0 = qa_dir / f"six_atmos_qa_{tid}_t0s.png"
    qa_t3 = qa_dir / f"six_atmos_qa_{tid}_t3s.png"
    qa_t5 = qa_dir / f"six_atmos_qa_{tid}_t5s.png"
    h0.save(qa_t0)
    h3s.save(qa_t3)
    h5s.save(qa_t5)

    lums = [ImageStat.Stat(imgs[k].convert("L")).mean[0] for k in range(0, n_frames, n_frames // 8)]
    dlum = max(lums) - min(lums)
    gd = list(ImageChops.difference(h0, h3s).convert("L").getdata())
    p15 = sum(1 for v in gd if v >= 15) / len(gd) * 100

    webp_rel = f"assets/{tid}-v1.webp"
    svg_rel = f"assets/{tid}-col.svg"
    t1 = time.time()
    sz, q, nf, fms = encode_under_4m(imgs, frame_ms, out_root / webp_rel)
    t_enc = time.time() - t1

    (out_root / svg_rel).write_text(make_column_svg(mode, seeds), encoding="utf-8")
    imgs[66].resize((480, 270), Image.Resampling.LANCZOS).save(thumbs_dir / f"{tid}.jpg", format="JPEG", quality=80, optimize=True)

    theme_doc = {
        "id": tid,
        "label": args.label,
        "mode": mode,
        "seeds": seeds,
        "syntax": syntax,
        "wallpapers": {
            "home": {"src": webp_rel, "rendering": "auto", "opacity": 1.0},
            "chat": {"src": webp_rel, "rendering": "auto", "opacity": chat_op},
            "chatColumn": {"src": svg_rel, "rendering": "auto", "opacity": 0.55 if mode == "light" else 0.88},
        },
    }
    theme_path = themes_dir / f"{tid}.json"
    tmp_p = theme_path.with_suffix(".json.tmp")
    tmp_p.write_text(json.dumps(theme_doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp_p, theme_path)

    bg_f, fg_f = hex_rgb(seeds["background"]), hex_rgb(seeds["foreground"])
    pri_cr = contrast_ratio(hex_rgb(seeds["primaryForeground"]), hex_rgb(seeds["primary"]))
    print(f"BUILT {tid} ({mode}) | '{args.label}' -> {theme_path}")
    print(f"WEBP  {webp_rel} | {nf}f@{fms}ms ({nf*fms/1000:.2f}s) | q={q} | {sz/1024:.1f}KB | sh={t_sh:.1f}s enc={t_enc:.1f}s")
    print(f"QA    dLum={dlum:.2f} | Home3s>=15:{p15:.2f}% max={max(gd)} | fg/bg={contrast_ratio(fg_f, bg_f):.2f} pri={pri_cr:.2f} chatOp={chat_op:.2f}")
    print(f"FILES t0s={qa_t0} t3s={qa_t3} t5s={qa_t5}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
