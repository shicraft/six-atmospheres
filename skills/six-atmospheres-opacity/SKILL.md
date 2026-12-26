---
name: six-atmospheres-opacity
description: >-
  Adjust Home, Chat, and reading-column wallpaper opacity for the Six Atmospheres
  (静谧六境) Antigravity theme plugin — globally or per-theme, via presets
  (subtle, balanced, vivid, full), exact values (0.05-1.0 / 5%-100%), or
  relative nudges (+0.15 / -10%). Use when the user asks to brighten, dim,
  inspect, reset, or customize wallpaper opacity for 静谧六境 / six-atmospheres.
---

# Six Atmospheres Opacity Tuner

This skill adjusts `wallpapers.home.opacity`, `wallpapers.chat.opacity`, and
`wallpapers.chatColumn.opacity` across all 8 theme JSONs (5 Dark + 3 Light) in
the installed `six-atmospheres` plugin. Users can also open the interactive
left-sidebar **静谧六境** Studio panel (`six_atmospheres_open_studio`) to drag
sliders with live Home/Chat previews.

## Workflow

1. **Interactive UI (optional)**: If the user wants visual sliders or previews,
   call `six_atmospheres_open_studio` on `six-atmospheres_studio` (or remind them
   they can click **静谧六境** directly in Antigravity's left sidebar).
2. **CLI / Direct script**: Locate `<plugin-dir>/scripts/set-opacity.py`
   (typically `~/.gemini/config/plugins/six-atmospheres/scripts/set-opacity.py`
   on macOS/Linux or `%USERPROFILE%\.gemini\config\plugins\six-atmospheres\scripts\set-opacity.py`
   on Windows) and run:
   - Show current values:
     `python3 <script> --show`
   - Apply a preset across all 8 themes (`subtle` 低调阅读, `balanced` 默认均衡, `vivid` 通透清晰, `full` 原图全亮):
     `python3 <script> --preset vivid`
   - Target only Dark or Light themes:
     `python3 <script> --theme 浅色 --chat 0.65`
   - Set exact opacity (accepts `0.65` or `65%`):
     `python3 <script> --chat 0.72`
   - Relative nudge (`+` brighter / `-` dimmer) for specific themes (accepts `01`-`06`, `05l`/`06l`, Chinese names like `水墨,青苔,竹林浅`, or English keywords like `concrete-light`):
     `python3 <script> --theme 水墨,青苔 --chat +0.15`
   - Adjust Home or reading-column SVG overlay too:
     `python3 <script> --home 0.9 --chat 0.65 --column 0.8`
3. **Report the updated table** clearly to the user and remind them:
   - Plugin JSON changes reload automatically; if the currently active theme
     does not visually update immediately, re-click **Apply** on
     [静谧六境 (Six Atmospheres)](customization://six-atmospheres) or switch
     briefly in **Settings > Appearance > Preset** and switch back.
   - Note that turning on Antigravity's **Strong contrast** setting adds a 55%
     veil over the Chat wallpaper stack; users with Strong contrast enabled
     typically prefer `--preset vivid` or `--chat 0.8`–`1.0`.
