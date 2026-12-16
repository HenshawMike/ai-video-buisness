# The Blender Engine (TBE) — 3D Asset Multi-Angle PS2 Capture Rig

Headless Blender engine designed for **one focused job**: exhaustively capturing 3D assets (`.glb`, `.gltf`, `.fbx`, `.obj`, `.blend`) from 9 locked PS2 camera angles + automatically stitching a 4-view `#808080` turnaround sheet ready for `the_character_engine/`, `the_prop_engine/`, and AI video/image rendering.

## Files
- [core/ps2_blender_capture_template.json](core/ps2_blender_capture_template.json) — Master v2.0 PS2 capture settings (matte shader, Workbench/EEVEE, 9 camera angles, zero game HUD)
- [core/blender_capture_rig.py](core/blender_capture_rig.py) — Headless Blender Python rig (auto-bounds framing, matte PS2 lighting, 9 renders)
- [core/run_capture.py](core/run_capture.py) — CLI validator, Blender launcher, and 4-view turnaround sheet stitcher

## Usage
```bash
# Dry-run validate any capture JSON
python3 the_blender_engine/core/run_capture.py path/to/capture.json --dry-run

# Capture all 9 PS2 angles + 4-view turnaround sheet (once Blender is installed)
python3 the_blender_engine/core/run_capture.py path/to/capture.json
```
