#!/usr/bin/env python3
"""Zero-dependency Python 3 stdio MCP App server for Six Atmospheres (静谧六境).

Exposes a global left-sidebar & aux-pane interactive Studio UI for previewing all
themes, switching the live Studio-linked theme slot, and tuning Home / Chat / Column
wallpaper opacities in real time.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path
from typing import Any

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
THEMES_DIR = PLUGIN_ROOT / "themes"
THUMBS_DIR = PLUGIN_ROOT / "assets" / "thumbs"
UI_HTML_PATH = PLUGIN_ROOT / "ui" / "app.html"

APP_URI = "ui://six-atmospheres/studio.html"
SERVER_NAME = "six-atmospheres-studio"
SERVER_VERSION = "3.1.0"

ACTIVE_SLOT_LABEL = "✦ 静谧六境 · 随工作台切换"
ACTIVE_SLOT_IDS: dict[str, str] = {
    "dark": "00-studio-active",
    "light": "00-studio-active-light",
}
SLOT_ID_SET = set(ACTIVE_SLOT_IDS.values())

BALANCED_CHAT: dict[str, float] = {
    "01-black-sand-beach": 0.48,
    "02-rainy-night-neon": 0.62,
    "03-dark-desert-dune": 0.62,
    "04-ink-wash-mountains": 0.58,
    "05-mossy-bamboo-forest": 0.60,
    "05-mossy-bamboo-light": 0.56,
    "06-exposed-concrete": 0.44,
    "06-exposed-concrete-light": 0.54,
}

BALANCED_COLUMN: dict[str, float] = {
    "04-ink-wash-mountains": 0.55,
    "05-mossy-bamboo-light": 0.55,
    "06-exposed-concrete-light": 0.55,
}

PRESETS: dict[str, dict[str, float]] = {
    "subtle":   {"home": 0.85, "chat_scale": 0.55, "col_scale": 0.72},
    "balanced": {"home": 1.00, "chat_scale": 1.00, "col_scale": 1.00},
    "vivid":    {"home": 1.00, "chat_scale": 1.35, "col_scale": 1.08},
    "full":     {"home": 1.00, "chat_scale": 2.00, "col_scale": 1.15},
}


def clamp_opacity(val: float) -> float:
    return round(max(0.05, min(1.0, float(val))), 2)


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    """Write JSON atomically so Antigravity's file watcher never observes a partial file."""
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def real_theme_files() -> list[Path]:
    return [p for p in sorted(THEMES_DIR.glob("*.json")) if p.stem not in SLOT_ID_SET]


def detect_active_slots(home_src_to_id: dict[str, str]) -> dict[str, str]:
    result: dict[str, str] = {"dark": "", "light": "", "label": ACTIVE_SLOT_LABEL}
    for mode, slot_id in ACTIVE_SLOT_IDS.items():
        slot_path = THEMES_DIR / f"{slot_id}.json"
        if not slot_path.is_file():
            continue
        try:
            d = json.loads(slot_path.read_text(encoding="utf-8"))
            home_src = str(d.get("wallpapers", {}).get("home", {}).get("src") or "")
            if home_src in home_src_to_id:
                result[mode] = home_src_to_id[home_src]
        except Exception:
            continue
    return result


def sync_slots_from_themes(updated_by_home_src: dict[str, dict[str, Any]]) -> None:
    """Keep paired active-slot JSONs in sync whenever their backing theme's opacities change."""
    if not updated_by_home_src:
        return
    for mode, slot_id in ACTIVE_SLOT_IDS.items():
        slot_path = THEMES_DIR / f"{slot_id}.json"
        if not slot_path.is_file():
            continue
        try:
            slot_data = json.loads(slot_path.read_text(encoding="utf-8"))
            home_src = str(slot_data.get("wallpapers", {}).get("home", {}).get("src") or "")
            src_data = updated_by_home_src.get(home_src)
            if src_data:
                slot_data["seeds"] = src_data["seeds"]
                slot_data["syntax"] = src_data["syntax"]
                slot_data["wallpapers"] = src_data["wallpapers"]
                atomic_write_json(slot_path, slot_data)
        except Exception:
            continue


def load_themes_payload() -> dict[str, Any]:
    themes: list[dict[str, Any]] = []
    home_src_to_id: dict[str, str] = {}
    for p in real_theme_files():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        tid = str(d.get("id") or p.stem)
        seeds = d.get("seeds", {})
        wp = d.get("wallpapers", {})
        home_src = str(wp.get("home", {}).get("src") or "")
        if home_src:
            home_src_to_id[home_src] = tid
        thumb_path = THUMBS_DIR / f"{tid}.jpg"
        thumb_uri = ""
        if thumb_path.is_file():
            b64 = base64.b64encode(thumb_path.read_bytes()).decode("ascii")
            thumb_uri = f"data:image/jpeg;base64,{b64}"
        themes.append({
            "id": tid,
            "label": str(d.get("label") or tid),
            "mode": str(d.get("mode") or "dark").lower(),
            "seeds": {
                "background": seeds.get("background", "#0E0E0D"),
                "foreground": seeds.get("foreground", "#EAEAEA"),
                "primary": seeds.get("primary", "#8BA4BD"),
                "primaryForeground": seeds.get("primaryForeground", "#0B0E12"),
                "codeForeground": seeds.get("codeForeground", "#A8C2DB"),
                "sidebar": seeds.get("sidebar", seeds.get("background", "#0A0A0A")),
                "card": seeds.get("card", "#161616"),
            },
            "opacities": {
                "home": float(wp.get("home", {}).get("opacity", 1.0)),
                "chat": float(wp.get("chat", {}).get("opacity", 0.55)),
                "column": float(wp.get("chatColumn", {}).get("opacity", 0.80)),
            },
            "balancedChat": BALANCED_CHAT.get(tid, 0.55),
            "thumb": thumb_uri,
        })
    return {
        "pluginName": "静谧六境 · Six Atmospheres",
        "version": SERVER_VERSION,
        "activeSlot": detect_active_slots(home_src_to_id),
        "themes": themes,
    }


def apply_theme_to_slot(theme_id: str) -> tuple[dict[str, Any], dict[str, str]]:
    tid = str(theme_id or "").strip()
    src_path = THEMES_DIR / f"{tid}.json"
    if not tid or tid in SLOT_ID_SET or not src_path.is_file():
        raise ValueError(f"Unknown themeId: {theme_id!r}")
    src_data = json.loads(src_path.read_text(encoding="utf-8"))
    mode = "light" if str(src_data.get("mode") or "dark").lower() == "light" else "dark"
    slot_id = ACTIVE_SLOT_IDS[mode]
    slot_path = THEMES_DIR / f"{slot_id}.json"
    slot_data = {
        "id": slot_id,
        "label": ACTIVE_SLOT_LABEL,
        "mode": mode,
        "seeds": src_data["seeds"],
        "syntax": src_data["syntax"],
        "wallpapers": src_data["wallpapers"],
    }
    atomic_write_json(slot_path, slot_data)
    info = {
        "themeId": tid,
        "label": str(src_data.get("label") or tid),
        "mode": mode,
        "slotId": slot_id,
        "slotLabel": ACTIVE_SLOT_LABEL,
    }
    return load_themes_payload(), info


def apply_opacity_update(args: dict[str, Any]) -> dict[str, Any]:
    theme_id = str(args.get("themeId") or "all").strip()
    preset = args.get("preset")
    home_v = args.get("home")
    chat_v = args.get("chat")
    col_v = args.get("column")

    files = real_theme_files()
    targets = files if theme_id in ("", "all") else [p for p in files if p.stem == theme_id]
    if not targets:
        raise ValueError(f"Unknown themeId: {theme_id!r}")

    updated_by_home_src: dict[str, dict[str, Any]] = {}
    for p in targets:
        data = json.loads(p.read_text(encoding="utf-8"))
        tid = str(data.get("id") or p.stem)
        wp = data.setdefault("wallpapers", {})
        if preset in PRESETS:
            cfg = PRESETS[preset]
            if "home" in wp:
                wp["home"]["opacity"] = clamp_opacity(cfg["home"])
            if "chat" in wp:
                base_chat = BALANCED_CHAT.get(tid, 0.55)
                wp["chat"]["opacity"] = clamp_opacity(base_chat * cfg["chat_scale"])
            if "chatColumn" in wp:
                default_col = 0.55 if str(data.get("mode", "dark")).lower() == "light" else 0.88
                base_col = BALANCED_COLUMN.get(tid, default_col)
                wp["chatColumn"]["opacity"] = clamp_opacity(base_col * cfg["col_scale"])
        if home_v is not None and "home" in wp:
            wp["home"]["opacity"] = clamp_opacity(float(home_v))
        if chat_v is not None and "chat" in wp:
            wp["chat"]["opacity"] = clamp_opacity(float(chat_v))
        if col_v is not None and "chatColumn" in wp:
            wp["chatColumn"]["opacity"] = clamp_opacity(float(col_v))
        atomic_write_json(p, data)
        home_src = str(wp.get("home", {}).get("src") or "")
        if home_src:
            updated_by_home_src[home_src] = data

    sync_slots_from_themes(updated_by_home_src)
    return load_themes_payload()


TOOLS = [
    {
        "name": "six_atmospheres_open_studio",
        "title": "静谧六境",
        "description": "Open the Six Atmospheres (静谧六境) interactive theme switcher & real-time wallpaper opacity studio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "modeFilter": {
                    "type": "string",
                    "enum": ["all", "dark", "light"],
                    "description": "Optional initial mode filter (all, dark, or light).",
                }
            },
            "additionalProperties": False,
        },
        "_meta": {
            "ui": {"resourceUri": APP_URI},
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "global", "title": "静谧六境"},
                    {"type": "aux_pane", "title": "静谧六境"},
                ]
            },
        },
    },
    {
        "name": "six_atmospheres_apply_theme",
        "title": "切换静谧六境工作台联动主题",
        "description": "Switch the active Dark or Light theme inside Six Atmospheres' live Studio-synced preset (✦ 静谧六境 · 随工作台切换).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "themeId": {
                    "type": "string",
                    "description": "Theme id (e.g. '02-rainy-night-neon' or '04-ink-wash-mountains').",
                }
            },
            "required": ["themeId"],
            "additionalProperties": False,
        },
        "_meta": {"ui": {"visibility": ["app", "model"]}},
    },
    {
        "name": "six_atmospheres_set_opacity",
        "title": "调整静谧六境壁纸透明度",
        "description": "Update Home, Chat, or reading-column wallpaper opacity (or apply subtle/balanced/vivid/full preset) for one or all Six Atmospheres themes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "themeId": {"type": "string", "description": "Theme id (e.g. '04-ink-wash-mountains') or 'all'."},
                "preset": {"type": "string", "enum": ["subtle", "balanced", "vivid", "full"]},
                "home": {"type": "number", "minimum": 0.05, "maximum": 1.0},
                "chat": {"type": "number", "minimum": 0.05, "maximum": 1.0},
                "column": {"type": "number", "minimum": 0.05, "maximum": 1.0},
            },
            "additionalProperties": False,
        },
        "_meta": {"ui": {"visibility": ["app", "model"]}},
    },
    {
        "name": "six_atmospheres_get_state",
        "title": "Get Studio State",
        "description": "Fetch current Six Atmospheres theme list, active slots, and opacities for the UI.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
]

RESOURCES = [
    {
        "uri": APP_URI,
        "name": "静谧六境 Studio",
        "description": "Interactive theme switcher and live wallpaper opacity studio for Six Atmospheres.",
        "mimeType": "text/html;profile=mcp-app",
        "_meta": {"ui": {"prefersBorder": False}},
    }
]


def send_msg(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle_request(req: dict[str, Any]) -> None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if req_id is None:
        return

    try:
        if method == "initialize":
            client_proto = params.get("protocolVersion") or "2025-03-26"
            send_msg({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": client_proto,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                },
            })
        elif method == "ping":
            send_msg({"jsonrpc": "2.0", "id": req_id, "result": {}})
        elif method == "tools/list":
            send_msg({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
        elif method == "resources/list":
            send_msg({"jsonrpc": "2.0", "id": req_id, "result": {"resources": RESOURCES}})
        elif method == "resources/read":
            uri = params.get("uri")
            if uri != APP_URI:
                raise ValueError(f"Unknown resource URI: {uri!r}")
            html = UI_HTML_PATH.read_text(encoding="utf-8")
            send_msg({
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "contents": [{
                        "uri": APP_URI,
                        "mimeType": "text/html;profile=mcp-app",
                        "text": html,
                        "_meta": {"ui": {"prefersBorder": False}},
                    }]
                },
            })
        elif method == "tools/call":
            name = params.get("name")
            args = params.get("arguments") or {}
            if name in ("six_atmospheres_open_studio", "six_atmospheres_get_state"):
                payload = load_themes_payload()
                if args.get("modeFilter"):
                    payload["modeFilter"] = args["modeFilter"]
                summary = f"Opened 静谧六境 Studio ({len(payload['themes'])} themes loaded)."
                send_msg({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": summary}],
                        "structuredContent": payload,
                    },
                })
            elif name == "six_atmospheres_apply_theme":
                payload, info = apply_theme_to_slot(args.get("themeId", ""))
                payload["applied"] = info
                send_msg({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{
                            "type": "text",
                            "text": f"Switched {info['mode']} Studio slot ({info['slotLabel']}) to {info['label']}.",
                        }],
                        "structuredContent": payload,
                    },
                })
            elif name == "six_atmospheres_set_opacity":
                payload = apply_opacity_update(args)
                lines = [
                    f"- {t['label']} ({t['mode']}): home={t['opacities']['home']:.2f}, chat={t['opacities']['chat']:.2f}, col={t['opacities']['column']:.2f}"
                    for t in payload["themes"]
                ]
                send_msg({
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": "Updated wallpaper opacity:\n" + "\n".join(lines)}],
                        "structuredContent": payload,
                    },
                })
            else:
                raise ValueError(f"Unknown tool: {name!r}")
        else:
            send_msg({
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            })
    except Exception as exc:
        send_msg({
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32000, "message": str(exc)},
        })


def main() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(req, dict):
            handle_request(req)


if __name__ == "__main__":
    main()
