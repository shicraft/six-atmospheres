---
name: six-atmospheres-add-theme
description: >-
  Turn any user-supplied background image (landscape, ink painting, photography,
  or artwork) into a living ~11s animated WebP theme (using the approved Song
  Ink Mountains living-motion engine) and add it directly into the
  six-atmospheres (静谧六境) plugin with auto-calibrated Dark/Light WCAG AAA
  palette, 60fps reading-column SVG, Studio thumbnail, and Home-mask visual QA.
  Use when the user shares an image or path and asks to turn it into an
  animated Antigravity theme or add a new theme to 静谧六境 / six-atmospheres.
---

# Six Atmospheres Theme Builder (Ink-Benchmark Living Motion)

Package any static wallpaper into a complete animated theme inside the
`six-atmospheres` plugin (`~/.gemini/config/plugins/six-atmospheres/`) using the
exact physics & quality pipeline distilled from the approved **水墨山峦 · Ink
Mountains** light-mode benchmark:

- **Zero global brightness flicker**: constant-variance periodic flow (`w0² + w1² ≡ 1`)
  across `240f @ 46ms = 11.04s` (`21.7 fps`), strictly `<= 3.85 MiB` (`loop=0`).
- **Zero full-frame camera wobble**: base art stays razor-sharp and compresses cleanly.
- **Home vertical fade-mask first**: Antigravity masks Home wallpapers vertically
  (`100%` at `0–12%`, `60%` at `35%`, `25%` at `55%`, `7%` at `72%`, `0%` at `85%+`),
  so visible motion (clouds/mist, optional soaring birds, foliage sway, drifting
  leaves) is calibrated and visually audited against the simulated Home mask on
  the very first pass.

## Workflow

1. **Inspect the user's image first** (read it once at medium resolution) to choose:
   - **Theme label & slug** (e.g., `西湖烟雨 · West Lake`, slug `west-lake`; the
     script auto-assigns the next numeric ID prefix like `07-west-lake`).
   - **Mode (`light` or `dark`)**: leave `--mode auto` unless the user specifies,
     or explicitly set `light` for bright/paper/daylight scenes and `dark` for
     night/moody scenes.
   - **Scene-appropriate motion flags** (never force mismatched elements):
     - `--cloud-strength <0.0-1.0>` (default `0.75`): flowing mountain mist/cloud
       veils gliding behind dark foreground silhouettes. Set `0` for indoor scenes.
     - `--birds <cranes|none>` (default `cranes`): diagonal `人`-echelon soaring
       birds in the upper sky (`--bird-y 0.08`, adjust above any tall peaks so
       birds never collide with silhouettes!). Set `none` for indoor/close-up art.
     - `--leaves <0-10>` (default `6`): slow-drifting curved `13–18px` leaves or
       petals (`--leaf-color R,G,B` optional, `--leaf-zone y0,y1` default `0.36,0.56`).
       Set `0` if no foliage/petals fit the scene.
     - `--sway-boxes "x0,y0,x1,y1;..."` (optional): normalized bounding boxes of
       hero trees/pines/branches for root-pinned elastic cantilever wind sway
       (`0px` at root -> `~5px` at outer crown tips, zero shear).
     - `--lift <0.0-0.08>` (default `0.03`): slight upward framing shift so key
       scenery sits higher in Home's bright upper half (bottom 10% feathers
       seamlessly into `background`).

2. **Run the one-command builder** at
   [scripts/add_theme.py](./scripts/add_theme.py):

   ```bash
   python3 ~/.gemini/config/plugins/six-atmospheres/skills/six-atmospheres-add-theme/scripts/add_theme.py \
     --image "/abs/path/to/wallpaper.jpg" \
     --label "中文名 · English Name" \
     --slug "short-slug" \
     --mode auto \
     --cloud-strength 0.75 \
     --birds cranes \
     --bird-y 0.085 \
     --leaves 6 \
     --sway-boxes "0.10,0.34,0.25,0.47;0.71,0.36,0.86,0.49"
   ```

   This single command automatically:
   - Compiles [scripts/living_motion.c](./scripts/living_motion.c) (cached in `/tmp`),
   - Renders & encodes `assets/<id>-v1.webp` (`<= 3.85 MiB`, `loop=0`),
   - Generates `assets/<id>-col.svg` (60fps reading-column overlay) and
     `assets/thumbs/<id>.jpg` (480×270 Studio card cover),
   - Auto-calibrates a WCAG AA/AAA `seeds` + `syntax` palette & safe `chat.opacity`
     and writes `themes/<id>.json`,
   - Saves Home-masked QA frames (`six_atmos_qa_<id>_{t0s,t3s,t5s}.png` in the
     system temp directory, exact paths printed on the `FILES ...` line) and
     prints luminance stability (`dLum`), Home-masked motion delta, and WCAG scores.

3. **Mandatory 1-pass Home-masked Visual QA**:
   - Inspect the `t0s` and `t3s` PNG paths printed on the `FILES ...` line
     (delegate to a read-only `research` subagent in long sessions) and verify:
     1. Motion is unmistakably visible at 1× in the Home-masked upper half;
     2. Birds (if enabled) fly cleanly in open sky without colliding with peaks;
     3. No hard clipping seams, flickering (`dLum < 2.0`), or mismatched leaf colors.
   - If any defect appears, adjust the corresponding flag (`--bird-y`,
     `--cloud-strength`, `--leaf-color`, `--sway-boxes`, etc.) and re-run
     `add_theme.py --id <same-id>` to overwrite cleanly in place.

4. **Refresh the live Studio sidebar & hand back**:
   - Because `scripts/mcp-server.py` and `scripts/set-opacity.py` discover
     `themes/*.json` dynamically, the new theme appears immediately in the
     left-sidebar **静谧六境** Studio UI (and supports one-click theme switching +
     opacity sliders automatically). Refresh the MCP server if needed:

     ```bash
     curl -sf -X POST \
       "http://${ANTIGRAVITY_LS_ADDRESS:-localhost:5387}/exa.language_server_pb.LanguageServerService/RefreshMcpServers" \
       -H "Content-Type: application/json" \
       -H "x-codeium-csrf-token: ${ANTIGRAVITY_CSRF_TOKEN}" \
       -d '{"serverName": "six-atmospheres_studio"}'
     ```

   - Never switch the user's active theme automatically; link
     `[静谧六境 (Six Atmospheres)](customization://six-atmospheres)` and tell
     them they can click the new card right inside the left-sidebar **静谧六境**
     page (or under **Settings > Appearance > Preset**).
   - Only `git commit` / `git push` if the user explicitly asks to sync to GitHub.
