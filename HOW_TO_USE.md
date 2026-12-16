# HOW TO USE THIS STUDIO — PS2 AI Video Production Playbook

Welcome to **`ai-video-business`** — your repeatable, JSON-driven **Nigerian PlayStation 2-era (2000–2006) 3D Animation Production Studio**, home of **Series #1: `THE BARISTER`**.

This guide shows you **step by step** how to go from a raw Nigerian story idea, book chapter, or street gist all the way to a finished, upload-ready episode.

---

## 1. Studio Folder Map (What Everything Does)

```text
ai-video-business/
├── HOW_TO_USE.md                  ← You are here (step-by-step operating manual)
├── MASTER_CREATIVE_DIRECTION.md   ← Studio constitution (Nigerian PS2 universe rules)
├── README.md                      ← Full technical index
│
├── the_character_engine/          ← WHO: Permanent characters (King, Chike, Dave, Bonny, Iva, etc.)
├── the_environment_asset/         ← WHERE: Permanent sets (THE BARISTER interior/exterior, Nigerian Road, etc.)
├── the_prop_engine/               ← WHAT: Reusable props (bar counter/fridge, ceiling fan, phones, keys, bottles)
├── the_motion_engine/             ← HOW THEY MOVE: PS2+ acting, gestures, blinks, wind/water physics
├── the_script_engine/             ← THE STORY: Writes & compiles timed scripts from real Nigerian gist/data
├── the_stitch_engine/             ← THE EDITOR: Joins 10s clips seamlessly into one flowing episode MP4
├── the_blender_engine/            ← OPTIONAL 3D: Headless Blender 9-angle PS2 asset capture rig
│
└── series/
    ├── THE BARISTER/              ← SERIES #1 (LOCKED)
    │   ├── core/                  ← Series Bible, Character Bible, Environment & Prop Bible, Manifest
    │   └── S1/                    ← Season 1 self-contained episode folders (assets + shots + audio + final MP4)
    └── 9JA/                       ← Standalone / test episodes
```

---

## 2. The 6-Step Episode Production Workflow

### Step 1 — Create Any New Character (Only Needed Once Per Character)
For `THE BARISTER`, all 5 main characters (**King, Chike, Dave, Bonny, Iva**) are already locked and ready.  
To add a new character later:
1. Copy an existing JSON (e.g., `the_character_engine/king/king.json`) and edit identity, skin hex, hair chunk, outfit, and voice.
2. Compile it:
   ```bash
   python3 the_character_engine/core/ps2_compile.py path/to/new_char.json
   ```
3. Copy `prompts.character_sheet` from `<slug>.compiled.json`, generate their 4-view `#808080` turnaround sheet, and save it to `the_character_engine/<slug>/pics/<slug>_character_sheet.jpg`.

---

### Step 2 — Create Any New Environment or Prop (Only Needed Once)
For `THE BARISTER`, the bar interior, exterior, and all 8 Season 1 Episode 1 props are already locked.  
To add a new location or prop:
```bash
# New environment
python3 the_environment_asset/core/ps2_env_compile.py path/to/env.json --strict-refs

# New prop
python3 the_prop_engine/core/ps2_prop_compile.py path/to/prop.json
```
Save the generated image into `pics/establishing_shot.jpg` (environments) or `pics/<slug>_sheet.jpg` (props).

---

### Step 3 — Write & Compile an Episode Script (From Any Nigerian Gist, Data, or Topic)
Every episode lives in `the_script_engine/<episode_slug>/<episode_slug>.json`.
- Set `"series_folder": "THE BARISTER"` and `"season": "S1"` so it auto-exports straight into Season 1.
- Set `"target_duration_s"` to whatever runtime you want (`60` = 1 min, `100` = 10 × 10s clips, `180` = 3 mins, `300` = 5 mins).
- Paste any real Nigerian stat, news gist, or book concept into `source_inspiration.raw_gist_or_data` and explain the human conflict in `dramatization_bridge.human_conflict`.

Compile the episode with strict asset checking:
```bash
python3 the_script_engine/core/ps2_script_compile.py \
  the_script_engine/the_barister_s1e01_who_is_really_paying/the_barister_s1e01_who_is_really_paying.json \
  --strict-refs
```

**What happens automatically:**
1. Validates timing math, word budget, silence/reaction breathing room, zero health bars/game HUD, and legal fictionalization.
2. Exports a **100% self-contained episode folder** into `series/THE BARISTER/S1/<ep_id>_<slug>/`:
   - `assets/` — auto-copies every required character sheet, environment plate, and prop sheet right into the episode folder
   - `shots/` — individual `shot_01.json` … `shot_10.json` + `all_shots.json`
   - `audio/` — `voice_batch_manifest.json`
   - `recommended_assets.json` + `README.md` — dynamic checklist showing Ready vs. Missing assets
   - `final_upload/` — waiting for your finished MP4

> **Pro Tip (Two Modes):** If you want an AI writer to draft the shots first, leave `"shots": []`, run `ps2_script_compile.py`, and copy `prompts.master_writer_prompt` from the `.compiled.json`!

---

### Step 4 — Generate Your 10-Second Video Clips in Google AI Studio
Open your episode's `S1` folder (for example, `series/THE BARISTER/S1/s1e01_who_is_really_paying/`):
1. Open **Google AI Studio** (video generation).
2. From `assets/`, attach:
   - The environment plate (`assets/environments/the_barister_interior/establishing_shot.jpg`)
   - The turnaround sheets of the characters in that shot (`assets/characters/king/king_character_sheet.jpg`, etc.)
   - Any key hero prop sheet if featured closely (`assets/props/...`)
3. Open `shots/shot_01.json` and paste its **`video_prompt`** (and `negative_prompt` if supported).
4. Generate the **10-second clip** and save it as `shot_01.mp4` inside a `clips/` folder in the episode directory.
5. Repeat for `shot_02.json` through `shot_10.json`.

---

### Step 5 — Generate or Record Authentic Nigerian Voices
Open `audio/voice_batch_manifest.json` — it lists every single spoken line in order with speaker, voice ID, delivery direction, and target filename.

Choose your voice workflow:
- **Fast / Free (Gemini TTS with Nigerian accent direction):**
  ```bash
  gemini-api tts --voice Charon --out line01.wav \
    "Speak in an authentic, grounded Lagos Nigerian English accent, warm baritone, natural cadence: Wait first. Why?"
  ```
- **Dedicated Nigerian AI Voices:** Paste lines from `voice_batch_manifest.json` into **YarnGPT** (Nigerian English / Pidgin / Yoruba / Igbo / Hausa) or **ElevenLabs** (Nigerian Voice Library).
- **Highest Quality (Unbeatable Cadence):** Record the lines yourself on a phone mic with real Nigerian timing & laughter, then convert into the 5 locked character voices via Speech-to-Speech.

---

### Step 6 — Stitch All 10s Clips Into One Flowing Episode MP4
Once your ten 10-second clips (`shot_01.mp4` … `shot_10.mp4`) are ready, create a stitch spec JSON (based on `the_stitch_engine/core/ps2_stitch_template.json`):
- Set `"series_episode_dir": "series/THE BARISTER/S1/s1e01_who_is_really_paying"`
- List your 10 clips in `clips[]` with optional `trim_start_s` / `trim_end_s` (to snip dead frames) and `transition_in` (`"hard_cut"` for snappy bar banter, `"dissolve"` for smooth flow)
- Optional: set `audio_master.ambience_track_path` to a continuous bar-ambience WAV so background sound never drops between cuts!

Run the stitch engine:
```bash
python3 the_stitch_engine/core/ps2_stitch_compile.py path/to/stitch.json
```
Your finished, normalized, upload-ready MP4 lands automatically in:
`series/THE BARISTER/S1/<ep_id>_<slug>/final_upload/<slug>.mp4` — ready for YouTube, TikTok, Reels, or Shorts!

---

## 3. Optional 3D Capture Path (`the_blender_engine/`)
When you install Blender (`sudo pacman -S blender`), you can capture 9 locked PS2 camera angles + a 4-view `#808080` turnaround sheet from any 3D `.glb`/`.fbx`/`.obj`/`.blend` asset:
```bash
python3 the_blender_engine/core/run_capture.py path/to/capture.json
```

---

## 4. Non-Negotiable Studio Rules (Enforced Automatically)
1. **Stories, Not Gameplay:** Clean cinematic frames — **ZERO health bars, ZERO minimaps, ZERO `[X] CONTINUE` prompts or game HUD**.
2. **PS2-Era Visual Lock:** Authentic 2000–2006 low-poly faceted models, matte 256px/512px retro textures, 30 fps unblurred crispness — never drift into photorealistic UE5 CGI.
3. **Commercial & Legal Safety:** `logo_policy: "blank"` / `signage_policy: "blank"` (only fictional `THE BARISTER` signage is readable); fictionalize real living people, politicians, and brands.
4. **Entertain First, Never Preach:** Messages emerge organically through Nigerian humour, character contradictions, and consequences — never textbook lectures.

---

## 5. Quick Command Cheat Sheet

| Task | Command |
| :--- | :--- |
| Compile a character | `python3 the_character_engine/core/ps2_compile.py the_character_engine/<slug>/<slug>.json` |
| Compile an environment | `python3 the_environment_asset/core/ps2_env_compile.py the_environment_asset/<slug>/<slug>.json --strict-refs` |
| Compile a prop | `python3 the_prop_engine/core/ps2_prop_compile.py the_prop_engine/<slug>/<slug>.json` |
| Compile a motion | `python3 the_motion_engine/core/ps2_motion_compile.py the_motion_engine/<slug>/<slug>.json --strict-refs` |
| Compile an episode & bundle assets into `S1/` | `python3 the_script_engine/core/ps2_script_compile.py the_script_engine/<slug>/<slug>.json --strict-refs` |
| Stitch 10s clips into final upload MP4 | `python3 the_stitch_engine/core/ps2_stitch_compile.py path/to/stitch.json` |
| Capture 9 PS2 angles in Blender | `python3 the_blender_engine/core/run_capture.py path/to/capture.json` |
