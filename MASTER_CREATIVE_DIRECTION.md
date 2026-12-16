# MASTER CREATIVE DIRECTION & SCRIPTWRITING BIBLE
## Nigerian PS2-Era Animation Universe

---

## PART I — MASTER CREATIVE DIRECTION (STUDIO CONSTITUTION)

### 1. Core Vision
Create a distinctive **Nigerian 3D animated storytelling universe** inspired by the visual aesthetics of the PlayStation 2 (2000–2006) generation of video games.

- **Nigerian-rooted, culturally expressive, entertaining, and intellectually meaningful.**
- Tell stories that reflect Nigerian and African realities, preserve cultural identity, explore societal problems, and communicate meaningful values.
- **Hierarchy of impact:** Entertain first, provoke thought second, and leave audiences with something worth remembering.

### 2. Visual Identity ("Lost Nigerian PS2 Game Brought to Life")
- Low-poly 3D character models with retro PlayStation 2 texture quality.
- Slightly exaggerated but believable character proportions; expressive faces and body language.
- Nostalgic environmental textures, distinctive Nigerian environments and architecture, atmospheric lighting and shadows.
- Cinematic camera angles and composition — **clean cinematic frame (NO health bars, NO minimaps, NO video-game HUD overlays; this is a show/film, not gameplay).**
- Deliberate physical movement and believable character animation.
- **Hard Guardrail:** Never drift into modern photorealistic CGI / Unreal Engine 5.

### 3. Nigerian Cultural Identity (Central, Not Backdrop)
- Incorporate Nigerian cities, villages, and communities; local architecture and street environments; traditional and contemporary Nigerian fashion; Nigerian names, languages, expressions, and mannerisms; cultural festivals, food, music, and traditions; family structures and community relationships; Nigerian humour and everyday experiences.
- **Depth & Authenticity:** Avoid reducing Nigeria to poverty, crime, or stereotypical African imagery.

### 4. Storytelling Philosophy (Organic Meaning, Never Preachy)
Every story carries an underlying message that **emerges naturally from events and character choices**, exploring three interconnected dimensions:

- **A. Cultural Storytelling:** African identity & heritage; traditional values vs. changing generations; cultural preservation; community, family & belonging; modernity vs. tradition.
- **B. Social Commentary:** Corruption & political manipulation; religious hypocrisy; educational shortcomings; social inequality & poverty; youth unemployment & misplaced priorities; tribalism, nepotism & social divisions; the culture of shortcuts & instant success.
- **C. Moral Storytelling:** Discipline & personal responsibility; integrity & honesty; faith & spirituality; family & sacrifice; courage & accountability; ambition, greed & consequences; wisdom, humility & compassion.

### 5. Creative Boundaries
- Do **not** drive stories with imported Western ideological trends or contemporary culture-war agendas.
- Do **not** force political/ideological messaging or create characters merely as mouthpieces for movements.
- Respect Nigerian/African cultural contexts; allow characters differing beliefs and perspectives; explore difficult subjects honestly; avoid preaching or moral grandstanding; avoid simplistic black-and-white heroes and villains; do not confuse cultural authenticity with hostility toward other cultures.

### 6. Three-Dimensional Character Development
Characters must feel like real people, not dialogue dispensers. Every major character carries:
- Distinct personality, personal ambitions, strengths & weaknesses, motivations & fears, believable background, distinctive speech patterns, physical mannerisms, and relationships that evolve across episodes.
- **Show through action:** Decisions, expressions, and silences communicate as much as words.

### 7. True Physical Animation Standard
Animation must go beyond moving static character images around a scene:
- **Characters:** Alternating-leg walks, believable running mechanics, natural sitting/standing, head & torso turns, expressive hand gestures while speaking, facial expressions & eye movement, weight shifts & balance, environmental object interaction, and physical reactions — with **anticipation, action, and follow-through**.
- **Objects & Environments:** Wind affecting vegetation and clothing, doors opening/closing, vehicles with wheel & suspension behaviour, water/smoke/dust effects, and believable collision, gravity, and momentum.

### 8. Cinematic Storytelling
Every shot serves a storytelling purpose: establishing shots, character close-ups, over-the-shoulder shots, wide environmental shots, reaction shots, camera tracking, intentional scene transitions, and carefully timed dialogue and silence.

### 9. Tone & Global Accessibility
Balance **Nigerian humour, drama, suspense, emotional storytelling, social criticism, nostalgia, and cultural pride** — deeply authentic for Nigerian audiences while remaining universally understandable and compelling to international viewers.

### 10. Final Creative Principle
Build an animation universe that feels **unmistakably Nigerian** — never imitating Western studios or foreign formulas. Make the audience laugh, think, question, reflect, and sometimes feel uncomfortable, with global storytelling quality and a distinctive PS2-era identity.

---

## PART II — EXHAUSTIVE NIGERIAN PS2 SCRIPTWRITING PROPERTIES (ENGINE SCHEMA BLUEPRINT)

### 1. Episode Identity, Theme & Format
- `episode_id`, `series_arc`, `part_number`
- `storytelling_dimensions`: `cultural_storytelling[]`, `social_commentary[]`, `moral_storytelling[]`
- `underlying_message` (emerges organically from plot/consequences — never preached)
- `creative_boundaries_check`: non-preachy, nuanced characters (no simplistic hero/villain), Nigerian-rooted (not Western culture-war), avoids poverty/crime stereotypes
- `tone_balance`: humour, drama, suspense, emotion, social criticism, nostalgia, cultural pride
- `accessibility`: authentic Nigerian depth + internationally legible context
- `platform` & `aspect_ratio` (`9:16` / `16:9`), `duration_s`, `word_budget` (~2.0–2.5 words/sec + silence beats)
- `clean_cinematic_frame: true` (zero health bars, zero game HUD)

### 2. Story Structure & Pacing
- **0–2.5s Cold Open Hook** (in media res — visual, line, or tension)
- **Premise & Core Conflict** (clear want vs. obstacle/temptation/dilemma)
- **Escalation Curve ("0 to 100" or Slow-Burn Tension)**
- **Organic Moral/Social Turn** (consequences unfold naturally from character choices)
- **Micro-Silences & Reaction Beats (`0.4s–1.5s`)**
- **Payoff / Ending Style:** Hard cut-to-black, deadpan beat, quiet reflective lingering shot, ironic twist, callback, or serialized Part 2 cliffhanger.

### 3. Character Depth & Social Dynamics (Per Scene)
- **Internal Profile:** Personality, ambition, strength, flaw/weakness, fear, hidden subtext, evolving relationship state.
- **Nigerian Social Hierarchy:** Elder vs. younger, Oga/boss vs. hustler, landlord vs. tenant, parent vs. child, community elder vs. modern youth, vendor/conductor vs. customer.
- **Non-Verbal Acting:** What the character *does* (hesitation, glance, posture shift, object handling) that reveals truth beyond their words.

### 4. Nigerian Linguistic & Dialogue Properties
- **Code-Switching Matrix:** Exact ratio of Nigerian Pidgin, Nigerian Standard English (NSE), local/Lagos street slang, and indigenous language flavor (Yoruba, Igbo, Hausa, etc.).
- **Register Shifts:** Switching between formal/corporate English and raw Pidgin under pressure or emotion.
- **Rhythm & Delivery Cues (for Voice/TTS):** Elongations (`"Omoooo"`, `"Abegggg"`, `"Chaiii"`), tonal interjections (`"Ahan!"`, `"Haba!"`, `"Na wa o!"`), interruptions (`--`), pauses (`...`), proverbs, hyperbole, and dramatic oaths.

### 5. Physical Animation, Gestures & Physics (`the_motion_engine/`)
- **Full-Body Mechanics:** Anticipation, action, follow-through; alternating-leg walk/run; natural sit/stand; weight shift & balance; torso/head turns; object interaction.
- **Nigerian Gesture Vocabulary:** Hands on head in shock, rhythmic clapping while lecturing, slow head-turn & side-eye, finger wagging, chest-out bravado to retreat, phone/receipt inspection, dramatic slump.
- **Environment & Object Physics:** Wind on hair/clothing/trees, doors opening/closing, vehicle wheels & suspension, water splash/wet cloth, dust/smoke, gravity & momentum.

### 6. Cultural & Environmental Grounding (`the_environment_asset/` & `the_prop_engine/`)
- Authentic Nigerian cities, villages, compounds, roads, markets, offices, churches/mosques, transit, and festivals.
- Traditional & contemporary Nigerian fashion, local food, music, and everyday plot-driving props (phone alerts, POS terminals, cash, generators, vehicles, household objects).

### 7. Cinematic Camera & Editing Grammar
- Shot-by-shot list (`shots[]`) with purpose-driven framing: establishing, wide environmental, medium two-shot, shot-reverse-shot, over-the-shoulder, tight close-up, reaction cutaway, camera tracking, intentional transitions, and timed silence.
- Optional mobile-safe captions (clean typography, never game HUD).

### 8. Sound Design, Voice Direction & Music
- Locked per-character voice profiles, energy curves (`calm` → `irritated` → `explosive` → `quiet reflection`), and authentic Nigerian cadence.
- Nigerian ambience beds (generator hum, danfo/road traffic, crickets, ceiling fan, rain on zinc roof, market/compound chatter).
- Dramatic/comedic stings (Nollywood reveal sting, sudden music cut-out, bank alert ping, door knock, thunder) and culturally resonant score (Afrobeats, Highlife, Fuji, acoustic/flute emotional cues).

### 9. Series Continuity & Production Compiler Gates
- Recurring cast arcs, evolving relationships, shared locations, and audience reflection/discussion hooks.
- Automated compiler checks: word-count-to-duration fit, hook timing, `--strict-refs` asset validation across all 4 engines, clean-frame enforcement (no game HUD/health bars), and blank-logo commercial safety.
