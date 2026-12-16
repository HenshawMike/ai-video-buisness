# S1E02 — Loud Luck (Upload Packet & Asset Recommendations)

- **Format:** `16:9` · `100.0s` · `30 fps` · Clean Cinematic Frame (Zero Game HUD)
- **Compiled Shots:** `shots/` (`10` shot JSONs + `all_shots.json`)
- **Voice Manifest:** `audio/voice_batch_manifest.json` (`19` lines)
- **Dynamic Asset Manifest:** [recommended_assets.json](recommended_assets.json)
- **Final Render for Upload:** drop final edited MP4 into `final_upload/`
- **Full Script:** [the_script_engine/loud_luck/README.md](../../the_script_engine/loud_luck/README.md)

## Dynamically Recommended Assets for This Episode
Summary: **5 ready / 0 missing characters** · **1 ready / 0 missing environments** · **2 ready / 8 missing props** · **1 physics/motion cues** · **19 voice lines** · **21 SFX cues**.

### Characters (`the_character_engine/`)
- [x] **King** (`king`, 7 shots) — Ready to use
- [x] **Chike** (`chike`, 4 shots) — Ready to use
- [x] **Dave** (`dave`, 8 shots) — Ready to use
- [x] **Bonny** (`bonny`, 5 shots) — Ready to use
- [x] **Iva** (`iva`, 5 shots) — Ready to use

### Environments (`the_environment_asset/`)
- [x] **`the_barister_interior`** (10 shots) — Ready to use

### Props (`the_prop_engine/`)
- [ ] **Dave's smartphone** (`hero_prop`, 5 shots) — Create 'dave_s_smartphone.json' in the_prop_engine/ and compile with ps2_prop_compile.py
- [ ] **round wooden table** (`hero_prop`, 2 shots) — Create 'round_wooden_table.json' in the_prop_engine/ and compile with ps2_prop_compile.py
- [ ] **unbranded bottle** (`hero_prop`, 2 shots) — Create 'unbranded_bottle.json' in the_prop_engine/ and compile with ps2_prop_compile.py
- [ ] **unbranded bottles** (`hero_prop`, 2 shots) — Create 'unbranded_bottles.json' in the_prop_engine/ and compile with ps2_prop_compile.py
- [ ] **drinking glasses** (`supporting_prop`, 1 shots) — Create 'drinking_glasses.json' in the_prop_engine/ and compile with ps2_prop_compile.py
- [ ] **King's clear glasses** (`supporting_prop`, 1 shots) — Create 'king_s_clear_glasses.json' in the_prop_engine/ and compile with ps2_prop_compile.py
- [ ] **unbranded glass** (`supporting_prop`, 1 shots) — Create 'unbranded_glass.json' in the_prop_engine/ and compile with ps2_prop_compile.py
- [ ] **unbranded malt bottle** (`supporting_prop`, 1 shots) — Create 'unbranded_malt_bottle.json' in the_prop_engine/ and compile with ps2_prop_compile.py
- [x] **bar_ceiling_fan** (`supporting_prop`, 0 shots) — Ready to use
- [x] **bar_counter_and_fridge** (`supporting_prop`, 0 shots) — Ready to use

### Physics & Motion Cues (`the_motion_engine/`)
- [ ] **`SHOT_03`** — Optional: create motion spec for SHOT_03 physics (Distant evening traffic headlights pass outside the tall glass windows.)

### Audio, Voices & SFX
- [ ] **Voices (19 lines):** Aoede, Charon, Kore, Orus, Puck
- [ ] **Ambience Bed:** Warm evening Nigerian neighbourhood bar ambience, ceiling fan air-whoosh, glass fridge hum, distant night street traffic
- [ ] **Music Cue:** Muffled hype bass from Dave's phone cutting out cleanly; warm dry Highlife guitar outro
- [ ] **SFX (21):** smartphone sliding across wooden table, muted hype beat from phone speaker, glass clink on wood, phone screen lock click, warm table laughter, phone sliding on wood, muffled hype music from phone, bottle set down, light chuckle from Bonny, soft bar murmur, hand clap emphasis, single calm knuckle tap on wood, quiet bar ambience, Dave tapping phone screen, quiet suspenseful bar murmur, Bonny sharp laugh, phone lock click, soft thud on wood, warm group laughter, five bottles clinking, Highlife acoustic guitar outro
