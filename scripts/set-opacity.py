#!/usr/bin/env python3
"""Adjust wallpaper opacity (home / chat / chatColumn) for Six Atmospheres theme files.

Zero external dependencies (Python 3 standard library only). Works on macOS, Linux, and Windows.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent.parent
THEMES_DIR = PLUGIN_DIR / "themes"
SLOT_IDS = {"00-studio-active", "00-studio-active-light"}

# Per-theme calibrated balanced defaults (compensated for each photograph's upper-half brightness)
BALANCED_CHAT = {
    "01-black-sand-beach": 0.48,
    "02-rainy-night-neon": 0.62,
    "03-dark-desert-dune": 0.62,
    "04-ink-wash-mountains": 0.58,
    "05-mossy-bamboo-forest": 0.60,
    "05-mossy-bamboo-light": 0.56,
    "06-exposed-concrete": 0.44,
    "06-exposed-concrete-light": 0.54,
}

# Light themes use a gentler reading-column overlay default than dark themes
BALANCED_COLUMN = {
    "04-ink-wash-mountains": 0.55,
    "05-mossy-bamboo-light": 0.55,
    "06-exposed-concrete-light": 0.55,
}

# Named presets scaling cleanly from subtle reading mode to full brightness
PRESETS = {
    "subtle":   {"home": 0.85, "chat_scale": 0.55, "col_scale": 0.72},
    "balanced": {"home": 1.00, "chat_scale": 1.00, "col_scale": 1.00},
    "vivid":    {"home": 1.00, "chat_scale": 1.35, "col_scale": 1.08},
    "full":     {"home": 1.00, "chat_scale": 2.00, "col_scale": 1.15},
}

# Friendly aliases (Chinese, English, index) for targeting specific themes
ALIASES = {
    "1": "01-black-sand-beach", "01": "01-black-sand-beach", "黑沙滩": "01-black-sand-beach", "black": "01-black-sand-beach", "sand": "01-black-sand-beach",
    "2": "02-rainy-night-neon", "02": "02-rainy-night-neon", "雨夜": "02-rainy-night-neon", "雨夜霓虹": "02-rainy-night-neon", "rain": "02-rainy-night-neon", "neon": "02-rainy-night-neon",
    "3": "03-dark-desert-dune", "03": "03-dark-desert-dune", "沙丘": "03-dark-desert-dune", "暗夜沙丘": "03-dark-desert-dune", "dune": "03-dark-desert-dune", "desert": "03-dark-desert-dune",
    "4": "04-ink-wash-mountains", "04": "04-ink-wash-mountains", "水墨": "04-ink-wash-mountains", "水墨山峦": "04-ink-wash-mountains", "ink": "04-ink-wash-mountains", "mountain": "04-ink-wash-mountains",
    "5": "05-mossy-bamboo-forest", "05": "05-mossy-bamboo-forest", "竹林": "05-mossy-bamboo-forest", "青苔": "05-mossy-bamboo-forest", "青苔竹林": "05-mossy-bamboo-forest", "moss": "05-mossy-bamboo-forest", "bamboo": "05-mossy-bamboo-forest",
    "5l": "05-mossy-bamboo-light", "05l": "05-mossy-bamboo-light", "竹林浅": "05-mossy-bamboo-light", "青苔浅": "05-mossy-bamboo-light", "bamboo-light": "05-mossy-bamboo-light",
    "6": "06-exposed-concrete", "06": "06-exposed-concrete", "混凝土": "06-exposed-concrete", "清水混凝土": "06-exposed-concrete", "concrete": "06-exposed-concrete",
    "6l": "06-exposed-concrete-light", "06l": "06-exposed-concrete-light", "混凝土浅": "06-exposed-concrete-light", "concrete-light": "06-exposed-concrete-light",
}


def clamp_opacity(val: float) -> float:
    """Antigravity requires wallpaper opacity strictly in (0, 1]."""
    return round(max(0.05, min(1.0, val)), 2)


def parse_opacity_spec(spec: str, current: float) -> float:
    """Parse absolute ('0.7', '70%') or relative ('+0.15', '-10%') opacity spec."""
    s = spec.strip()
    is_pct = s.endswith("%")
    if is_pct:
        s = s[:-1].strip()
    is_rel = s.startswith(("+", "-"))
    try:
        num = float(s)
    except ValueError as exc:
        raise ValueError(f"Invalid opacity value: {spec!r}") from exc
    if is_pct or (not is_rel and 2.0 <= num <= 100.0):
        # Treat explicit '%' or 2..100 values like '65' as percentages; 1.0<num<2.0 clamps cleanly to 1.0
        num = num / 100.0
    return clamp_opacity(current + num if is_rel else num)


def resolve_targets(theme_arg: str, all_files: list[Path]) -> list[Path]:
    """Match 'all' or comma-separated theme names/indices/Chinese keywords."""
    if not theme_arg or theme_arg.strip().lower() == "all":
        return all_files
    by_id = {p.stem: p for p in all_files}
    matched: list[Path] = []
    seen: set[str] = set()
    for raw_tok in theme_arg.split(","):
        tok = raw_tok.strip().lower()
        if not tok:
            continue
        if tok in ("dark", "深色", "light", "浅色"):
            want_mode = "light" if tok in ("light", "浅色") else "dark"
            for tid, p in by_id.items():
                data = json.loads(p.read_text(encoding="utf-8"))
                if str(data.get("mode", "dark")).lower() == want_mode and tid not in seen:
                    seen.add(tid)
                    matched.append(p)
            continue
        target_id = ALIASES.get(tok)
        if not target_id:
            # Substring match against id or label
            for tid, p in by_id.items():
                data = json.loads(p.read_text(encoding="utf-8"))
                if tok in tid.lower() or tok in str(data.get("label", "")).lower():
                    target_id = tid
                    break
        if not target_id or target_id not in by_id:
            raise ValueError(f"Unknown theme selector: {raw_tok!r}")
        if target_id not in seen:
            seen.add(target_id)
            matched.append(by_id[target_id])
    return matched


def print_table(files: list[Path]) -> None:
    print(f"{'ID':27s} | {'Mode':5s} | {'Label':24s} | {'Home':6s} | {'Chat':6s} | {'Column':6s}")
    print("-" * 89)
    for p in files:
        d = json.loads(p.read_text(encoding="utf-8"))
        wp = d.get("wallpapers", {})
        h = wp.get("home", {}).get("opacity", 1.0)
        c = wp.get("chat", {}).get("opacity", 0.0)
        col = wp.get("chatColumn", {}).get("opacity", 0.0)
        mode = str(d.get("mode", "dark"))
        print(f"{d['id']:27s} | {mode:5s} | {d['label']:24s} | {h:6.2f} | {c:6.2f} | {col:6.2f}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Adjust wallpaper opacity for Six Atmospheres themes.")
    parser.add_argument("--show", action="store_true", help="Show current wallpaper opacities without modifying files.")
    parser.add_argument("--theme", default="all", help="Target theme(s): 'all' or comma-separated IDs/names/numbers (e.g. '水墨,竹林' or '04,05').")
    parser.add_argument("--preset", choices=list(PRESETS.keys()), help="Apply a named opacity preset (subtle / balanced / vivid / full).")
    parser.add_argument("--home", help="Set/nudge home wallpaper opacity (e.g. 1.0, 80%, -0.1).")
    parser.add_argument("--chat", help="Set/nudge chat wallpaper opacity (e.g. 0.65, 70%, +0.15).")
    parser.add_argument("--column", help="Set/nudge chatColumn SVG overlay opacity (e.g. 0.9, -0.2).")
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    # Allow negative relative values like '--chat -10%' or '--home -0.1' without requiring '='
    norm_argv: list[str] = []
    i = 0
    while i < len(raw_argv):
        tok = raw_argv[i]
        if tok in ("--home", "--chat", "--column") and i + 1 < len(raw_argv) and raw_argv[i + 1].startswith("-"):
            norm_argv.append(f"{tok}={raw_argv[i + 1]}")
            i += 2
        else:
            norm_argv.append(tok)
            i += 1
    args = parser.parse_args(norm_argv)

    all_files = [p for p in sorted(THEMES_DIR.glob("*.json")) if p.stem not in SLOT_IDS]
    if not all_files:
        print(f"No theme files found in {THEMES_DIR}", file=sys.stderr)
        return 1

    if args.show or not any((args.preset, args.home, args.chat, args.column)):
        print_table(all_files)
        return 0

    try:
        targets = resolve_targets(args.theme, all_files)
    except ValueError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 2

    updated_by_home_src: dict[str, dict] = {}
    for p in targets:
        data = json.loads(p.read_text(encoding="utf-8"))
        tid = data["id"]
        wp = data.setdefault("wallpapers", {})

        if args.preset:
            cfg = PRESETS[args.preset]
            if "home" in wp:
                wp["home"]["opacity"] = clamp_opacity(cfg["home"])
            if "chat" in wp:
                base_chat = BALANCED_CHAT.get(tid, 0.55)
                wp["chat"]["opacity"] = clamp_opacity(base_chat * cfg["chat_scale"])
            if "chatColumn" in wp:
                default_col = 0.55 if str(data.get("mode", "dark")).lower() == "light" else 0.88
                base_col = BALANCED_COLUMN.get(tid, default_col)
                wp["chatColumn"]["opacity"] = clamp_opacity(base_col * cfg["col_scale"])

        if args.home is not None and "home" in wp:
            wp["home"]["opacity"] = parse_opacity_spec(args.home, float(wp["home"].get("opacity", 1.0)))
        if args.chat is not None and "chat" in wp:
            wp["chat"]["opacity"] = parse_opacity_spec(args.chat, float(wp["chat"].get("opacity", 0.55)))
        if args.column is not None and "chatColumn" in wp:
            wp["chatColumn"]["opacity"] = parse_opacity_spec(args.column, float(wp["chatColumn"].get("opacity", 0.88)))

        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, p)
        home_src = str(wp.get("home", {}).get("src") or "")
        if home_src:
            updated_by_home_src[home_src] = data

    # Keep paired Studio active slots synced when their backing theme's opacity changes
    for slot_id in SLOT_IDS:
        sp = THEMES_DIR / f"{slot_id}.json"
        if not sp.is_file():
            continue
        sd = json.loads(sp.read_text(encoding="utf-8"))
        hs = str(sd.get("wallpapers", {}).get("home", {}).get("src") or "")
        if hs in updated_by_home_src:
            sd["wallpapers"] = updated_by_home_src[hs]["wallpapers"]
            tmp = sp.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(sd, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, sp)

    print_table(all_files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
