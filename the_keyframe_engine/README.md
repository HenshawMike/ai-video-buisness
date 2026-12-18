# THE KEYFRAME ENGINE (`the_keyframe_engine`)

Deterministic, continuity-locked compiler for **AI-rendered 3D PS2 Scene Keyframes** (the starting frames you feed into Higgsfield, Google AI Studio, or Kling).

## Why This Engine Exists
Every rule in `the_keyframe_engine` was forged from live production testing to permanently eliminate the 8 classic AI storyboard failures:

1. **GATE 1 — 3D Floor-Plan Spatial Lock:** You define the room's compass walls (`north`, `east`, `south`, `west`) and each character's fixed seat once. The compiler mathematically computes **screen-left vs. screen-right** for every camera angle — preventing flipped seats and vanishing benchmates.
2. **GATE 2 — 30-Degree Film Cut Rule:** Blocks adjacent shots from repeating the same `(camera_rig, camera_elevation, camera_facing)` (no pasted-shoulder jump cuts!) and forces `tight_eye_level_ots` frames to fill `>= 55%` chest-up.
3. **GATE 3 — 3-Reference-Image Cap Solver:** Nano Banana caps `ImagePaths` at 3 references per call. Whenever a shot has 3+ characters + 1 environment plate, the compiler **automatically splits it into a deterministic 2-pass plan** (`Pass 1: Base Scene [3 refs]` → `Pass 2: Surgical Identity Lock [2 refs]`) so no character's face or skin tone ever drifts.
4. **GATE 4 — Wall-Flush & PS2 Furniture Lock:** Enforces `wall_flush_side` and `no_phantom_tables: true` plus your exact chunky PS2 booth/chair spec so tables stay flush against the window and backrests never disappear.
5. **GATE 5 — Retro PS2 Fidelity Ceiling:** Prevents modern HD / glossy café bokeh drift by locking every shot to your environment plate's gritty 2003–2004 low-poly texture budget.
6. **GATE 6 — Clean Cinematic Frame Rule:** Hard-blocks health bars, minimaps, `[X] CONTINUE`, and game HUD overlays.
7. **GATE 7 — Anti-Cutout 3D Scene Rule:** Enforces `keyframe_mode: "ai_rendered_3d_scene"` (forbids flat 2D sprite collages for video starting frames).
8. **GATE 8 — Commercial & Brand Safety:** Enforces `logo_policy: "blank"` and `signage_policy: "blank"`.

## Usage

Run the built-in 6-gate self-test:
```bash
python3 the_keyframe_engine/core/ps2_keyframe_compile.py --self-test
```

Compile any episode keyframe pack:
```bash
python3 the_keyframe_engine/core/ps2_keyframe_compile.py \
  the_keyframe_engine/after_hours_s1e01/after_hours_s1e01_keyframes.json
```

This outputs `after_hours_s1e01_keyframes.compiled.json` containing:
- Validated 3D → 2D screen projections for every shot
- Exact 1-pass or 2-pass `ImagePaths` + Nano Banana prompts (strictly `<= 3` refs per pass)
- Ready-to-paste Higgsfield Image-to-Video prompts (`< 200` tokens, motion-first, positive-phrased)
