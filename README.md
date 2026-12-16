# PS2 AI Video Production Studio

A repeatable, JSON-driven production pipeline for creating **PS2-era (2000–2006) 3D game characters, environments, scenes, and animated videos**.

Every character is defined once in a structured JSON spec and compiled into consistent, tool-ready prompts so appearance, skin tone, hair, outfits, and retro PS2 aesthetics stay locked across every image and video frame.

---

## Project Structure

```text
.
├── README.md                          # Project overview & workflow guide
├── MASTER_CREATIVE_DIRECTION.md       # Nigerian PS2-Era Animation Universe creative bible
├── the_character_engine/              # Character creation, compilation & assets (TCE)
│   ├── core/
│   │   ├── ps2_character_template.json  # Master v2.0 schema & PS2 defaults
│   │   ├── ps2_compile.py               # Prompt compiler + rights/validation gates
│   │   └── render_ps2_cutscene.py       # Local 3D PS2 cutscene & audio renderer
│   ├── marco_vega/                    # Character folder (auto-created by compiler)
│   │   ├── README.md                  # Character profile, sheet & drift checklist
│   │   ├── marco_vega.json            # Source-of-truth character spec
│   │   ├── marco_vega.compiled.json   # Compiled tiered prompts & manifest
│   │   ├── pics/                      # Turnaround sheets, refs & preview frames
│   │   └── media/                     # Rendered videos & voice/SFX audio
│   └── zuri_kane/                     # Example reference character
│       ├── README.md
│       ├── zuri_kane.json
│       ├── zuri_kane.compiled.json
│       └── pics/
└── the_environment_asset/             # PS2 environments, props, food & weather engine (TEA)
    ├── core/
    │   ├── ps2_environment_template.json  # Master v2.0 PS2 world schema & defaults
    │   └── ps2_env_compile.py             # Environment compiler + real-place/signage gates
    ├── midnight_diner_corner/             # Example environment (auto-created by compiler)
    │   ├── README.md
    │   ├── midnight_diner_corner.json
    │   ├── midnight_diner_corner.compiled.json
    │   └── pics/
    ├── nigerian_road/                     # Real-place Nigerian expressway environment
    │   ├── README.md
    │   ├── nigerian_road.json
    │   ├── nigerian_road.compiled.json
    │   └── pics/
    └── dark_slate_elevator_lobby/         # Real-place PS2 dark slate elevator lobby (ENV-03)
        ├── README.md
        ├── dark_slate_elevator_lobby.json
        ├── dark_slate_elevator_lobby.compiled.json
        └── pics/
└── the_prop_engine/                   # Standalone reusable PS2 objects, food, vehicles & products (TPE)
    ├── core/
    │   ├── ps2_prop_template.json         # Master v2.0 PS2 prop schema & defaults
    │   └── ps2_prop_compile.py            # Prop compiler + logo/rights gates
    └── retro_boombox/                     # Example prop (auto-created by compiler)
        ├── README.md
        ├── retro_boombox.json
        ├── retro_boombox.compiled.json
        └── pics/
└── the_motion_engine/                 # PS2+ character motion, pose/reaction refs & wind/water physics (TME)
    ├── core/
    │   ├── ps2_motion_template.json       # Master v2.0 PS2+ motion & physics schema
    │   ├── ps2_motion_compile.py          # Motion compiler + character auto-linker + consent/drift gates
    │   └── render_ps2plus_cutscene.py     # Local PS2+ cutscene renderer (lip-sync, blinks, HUD, CRT)
    ├── mia_wind_splash_reaction/          # Example motion (auto-linked to Mia)
    │   ├── README.md
    │   ├── mia_wind_splash_reaction.json
    │   ├── mia_wind_splash_reaction.compiled.json
    │   └── pics/
    └── marco_vega_elevator_cutscene/      # MO-02 Marco Vega PS2+ elevator cutscene (linked to ENV-03)
        ├── README.md
        ├── marco_vega_elevator_cutscene.json
        ├── marco_vega_elevator_cutscene.compiled.json
        └── pics/
└── the_script_engine/                 # Nigerian PS2-era episode scripts, real gist/data ingestion & shot lists (TSE)
    ├── core/
    │   ├── ps2_script_template.json       # Master v2.0 Nigerian PS2 script & creative-direction schema
    │   └── ps2_script_compile.py          # Dual-mode compiler (Writer Prompt + Shot/TTS Production Packet)
    └── the_shortcut/                      # EP-01 60s Nigerian PS2 episode (linked to ENV-02 Nigerian Road)
        ├── README.md                      # Human-readable Animation Script & Voice Batch Manifest
        ├── the_shortcut.json
        └── the_shortcut.compiled.json
└── series/                            # Flagship series & auto-exported upload packets
    ├── README.md
    ├── THE BARISTER/                  # SERIES #1 (LOCKED) — Nigerian PS2 conversational series
    │   ├── README.md                  # Show hub
    │   ├── core/                      # Permanent Bibles (SERIES, CHARACTER, ENVIRONMENT_AND_PROP) & manifest
    │   └── S1/                        # Season 1 episodes (auto-bundles all required assets, shots, audio & final MP4 per ep)
    └── 9JA/
        └── ep_01_the_shortcut/        # Standalone 60s Nigerian PS2 episode packet
        ├── README.md
        ├── recommended_assets.json    # Dynamic Ready vs. Missing asset checklist per episode
        ├── shots/                     # shot_01.json .. shot_12.json + all_shots.json
        ├── audio/                     # voice_batch_manifest.json + WAVs
        └── final_upload/              # Final upload-ready MP4s
└── the_blender_engine/                # Headless Blender 3D PS2 multi-angle asset capture rig (TBE)
    ├── README.md
    ├── core/
    │   ├── ps2_blender_capture_template.json  # 9-angle PS2 matte capture config
    │   ├── blender_capture_rig.py             # Headless Blender capture script
    │   └── run_capture.py                     # CLI validator, runner & 4-view turnaround stitcher
    └── examples/
        └── marco_vega_capture.json
└── the_stitch_engine/                 # Seamless 10s video clip stitching & flow engine (TST)
    ├── README.md
    └── core/
        ├── ps2_stitch_template.json   # Master v2.0 clip-flow, transition & ambience bed schema
        └── ps2_stitch_compile.py      # FFmpeg normalizer, xfade/acrossfade stitcher & series uploader
```

---

## Production Workflow

### 1. Create or Edit a Character
Copy an existing character JSON (e.g. `the_character_engine/marco_vega/marco_vega.json`) and edit only the fields that differ from `the_character_engine/core/ps2_character_template.json`.

### 2. Compile Prompts (Auto-Creates Character Folder)
```bash
python3 the_character_engine/core/ps2_compile.py path/to/character.json
```
The compiler validates the spec and automatically creates `the_character_engine/<character_name>/` and `pics/`, writing `<character_name>.json` and `<character_name>.compiled.json` inside it.

Optional strict reference check (blocks compile if any referenced image file is missing on disk):
```bash
python3 the_character_engine/core/ps2_compile.py path/to/character.json --strict-refs
```

### 3. Generate the Master Character Sheet First
1. Copy `prompts.character_sheet` (and `negative_prompt`) from `<character_name>.compiled.json`.
2. Generate a 4-view neutral A-pose turnaround on flat `#808080` grey with no UI or scene.
3. Verify it against `drift_checklist` and save the approved sheet into `the_character_engine/<character_name>/pics/`.

### 4. Generate Story Frames & Videos
Attach the approved turnaround sheet as your character reference image, then pick the prompt tier that fits your generator:

| Prompt Tier | Best For |
| --- | --- |
| `micro_77_token_safe` | Strict 77-token models (hard-capped ≤ 77 est. tokens) |
| `short` | Midjourney & compact-prompt tools |
| `medium` | Flux, GPT-Image, Imagen (character + pose) |
| `character_sheet` | Clean 4-view turnaround sheet on neutral grey |
| `long` | Full story frame with scene, lighting, props & PS2 HUD |
| `video_motion` | Video tools (Gemini Omni / Veo, Kling, Runway) |

### 5. Create & Compile Environments
```bash
python3 the_environment_asset/core/ps2_env_compile.py path/to/environment.json
```
Auto-creates `the_environment_asset/<env_name>/`, `pics/`, and `README.md`, compiling `micro_77_token_safe`, `short`, `medium`, `long`, `establishing_shot` (empty hero plate), `angle_variant`, `isometric_cutaway`, and `video_ambience`.

### 6. Create & Compile Standalone Props / Objects
```bash
python3 the_prop_engine/core/ps2_prop_compile.py path/to/prop.json
```
Auto-creates `the_prop_engine/<prop_name>/`, `pics/`, and `README.md`, compiling `micro_77_token_safe`, `short`, `medium`, `prop_sheet` (4-view turnaround on `#808080` grey), and `hero_closeup`.

### 7. Create & Compile Character Motion & Environmental Physics
```bash
python3 the_motion_engine/core/ps2_motion_compile.py path/to/motion.json --strict-refs
```
Auto-links the target character from `the_character_engine/<slug>/` (including their approved turnaround sheet), auto-creates `the_motion_engine/<motion_name>/` + `pics/` + `README.md`, and compiles `micro_77_token_safe`, `short`, `medium`, `long_video_prompt`, `keyframe_pose_prompt`, and `timeline_beats`.

### 8. Write & Compile Nigerian PS2-Era Scripts (With Real Data / Gist)
```bash
python3 the_script_engine/core/ps2_script_compile.py path/to/episode.json --strict-refs
```
Dual-mode compiler governed by [MASTER_CREATIVE_DIRECTION.md](MASTER_CREATIVE_DIRECTION.md):
- **Mode A (Writer Prompt):** Leave `shots: []`, paste real Nigerian data/gist + cast + duration → compiles an exhaustive `master_writer_prompt` to generate a timed, non-preachy episode JSON.
- **Mode B (Production Packet):** Populate `shots[]` → validates timing math, word budget, silence/reaction ratio, zero health bars/game HUD, legal fictionalization, and `--strict-refs` asset links, then outputs per-shot video/keyframe prompts, a `voice_batch_manifest` for `gemini-api tts`, and a clean Animation Script `README.md`.

---

## Commercial & Rights Guardrails

Because this pipeline powers commercial and client video work, `ps2_compile.py` enforces hard gates at compile time:
- **Adults only:** `safety_and_rights.is_adult` must be `true`.
- **No public figures:** `public_figure: true` is blocked outright.
- **Consent gate:** Real-person likeness (`self`, `consenting_adult_real`, `licensed`) requires `consent_confirmed: true`.
- **Logo safety:** Defaults to `logo_policy: "blank"` (strips brand logos/text). Combining `commercial_use: true` with `reference_personal_use_only` is blocked across clothing, footwear, and accessories.

---

## Character Roster
- **[MV-01 — Marco Vega](the_character_engine/marco_vega/README.md)** — Muscular athletic street/gym brawler (sheet + 10s PS2 cutscene ready)
- **[MI-01 — Mia](the_character_engine/mia/README.md)** — Night-owl indie DJ and street artist (sheet ready)
- **[JK-01 — Jake](the_character_engine/jake/README.md)** — Underground street racer and late-night mechanic (sheet ready)
- **[ZK-01 — Zuri Kane](the_character_engine/zuri_kane/README.md)** — Ex-courier turned reluctant action hero (template reference character)
# ai-video-buisness
