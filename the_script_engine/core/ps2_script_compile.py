#!/usr/bin/env python3
"""PS2 Script Engine v2.0 — Nigerian PS2-Era Animation Script Compiler & Guardrails.

Dual-Mode Compiler:
  - Mode A (Writer Prompt): Compiles premise + real Nigerian data/gist + cast + Master Creative Direction
    into an exhaustive, repeatable `master_writer_prompt` for generating timed episode JSONs.
  - Mode B (Production Packet): When `shots[]` is populated, validates timing math, word budget,
    silence/reaction ratio, clean cinematic framing (no health bars/HUD), legal/defamation fictionalization,
    and cross-engine asset links (`--strict-refs`), then emits per-shot video/keyframe/Blender prompts,
    a `voice_batch_manifest` for TTS, and a human-readable Animation Script `README.md`.
"""
import argparse
import copy
import json
import os
import re
import shutil
import sys

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_ROOT = os.path.dirname(CORE_DIR)
STUDIO_ROOT = os.path.dirname(ENGINE_ROOT)
TEMPLATE_PATH = os.path.join(CORE_DIR, "ps2_script_template.json")

CHAR_ENGINE_ROOT = os.path.join(STUDIO_ROOT, "the_character_engine")
ENV_ENGINE_ROOT = os.path.join(STUDIO_ROOT, "the_environment_asset")
PROP_ENGINE_ROOT = os.path.join(STUDIO_ROOT, "the_prop_engine")
MOTION_ENGINE_ROOT = os.path.join(STUDIO_ROOT, "the_motion_engine")
SERIES_ROOT = os.path.join(STUDIO_ROOT, "series")

BANNED_HUD_PATTERNS = [
    r"\bhealth\s*bar\b",
    r"\bminimap\b",
    r"\bpress\s+x\b",
    r"\[x\]\s*continue",
    r"\bgame\s*hud\b",
    r"\bvideo\s*game\s*ui\b",
]

LECTURE_PATTERNS = [
    r"\baccording\s+to\s+(?:recent\s+)?statistics\b",
    r"\bresearch\s+shows\s+that\b",
    r"\bin\s+conclusion,\s+we\s+must\b",
    r"\bthe\s+moral\s+of\s+(?:this|the)\s+story\s+is\b",
]


def deep_merge(base, override):
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def slugify(text):
    s = re.sub(r"[^a-z0-9]+", "_", str(text or "").strip().lower())
    return s.strip("_") or "untitled_episode"


def count_words(text):
    return len(re.findall(r"[A-Za-z0-9₦']+|[A-Za-z]+", str(text or "")))


def resolve_studio_assets(spec, strict_refs=False):
    errors = []
    warnings = []
    resolved = {
        "characters": {},
        "environments": {},
        "props": {},
        "motions": {},
    }

    # 1. Characters
    for c in spec.get("cast", []):
        slug = c.get("character_slug", "").strip()
        if not slug:
            continue
        c_dir = os.path.join(CHAR_ENGINE_ROOT, slug)
        c_json = os.path.join(c_dir, f"{slug}.json")
        if os.path.isfile(c_json):
            with open(c_json, "r", encoding="utf-8") as f:
                cdata = json.load(f)
            pics_dir = os.path.join(c_dir, "pics")
            sheets = []
            if os.path.isdir(pics_dir):
                sheets = sorted(
                    os.path.join("the_character_engine", slug, "pics", p)
                    for p in os.listdir(pics_dir)
                    if p.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
                )
            resolved["characters"][slug] = {
                "found": True,
                "json_path": os.path.relpath(c_json, STUDIO_ROOT),
                "name": cdata.get("name", c.get("name", slug)),
                "sheets": sheets,
            }
        else:
            msg = f"Linked character '{slug}' not found in the_character_engine/{slug}/"
            if c.get("is_linked_in_character_engine") and strict_refs:
                errors.append(msg)
            else:
                warnings.append(msg + " (new episode character — generate sheet in the_character_engine before final render)")
            resolved["characters"][slug] = {"found": False, "name": c.get("name", slug)}

    # 2. Environments
    for env_slug in spec.get("linked_assets", {}).get("environments", []):
        e_dir = os.path.join(ENV_ENGINE_ROOT, env_slug)
        e_json = os.path.join(e_dir, f"{env_slug}.json")
        if os.path.isfile(e_json):
            with open(e_json, "r", encoding="utf-8") as f:
                edata = json.load(f)
            plate = os.path.join(e_dir, "pics", "establishing_shot.jpg")
            resolved["environments"][env_slug] = {
                "found": True,
                "json_path": os.path.relpath(e_json, STUDIO_ROOT),
                "name": edata.get("name", env_slug),
                "establishing_shot": os.path.relpath(plate, STUDIO_ROOT) if os.path.isfile(plate) else None,
            }
        else:
            msg = f"Linked environment '{env_slug}' not found in the_environment_asset/{env_slug}/"
            (errors if strict_refs else warnings).append(msg)
            resolved["environments"][env_slug] = {"found": False}

    # 3. Props
    for prop_slug in spec.get("linked_assets", {}).get("props", []):
        p_dir = os.path.join(PROP_ENGINE_ROOT, prop_slug)
        p_json = os.path.join(p_dir, f"{prop_slug}.json")
        if os.path.isfile(p_json):
            resolved["props"][prop_slug] = {
                "found": True,
                "json_path": os.path.relpath(p_json, STUDIO_ROOT),
            }
        else:
            msg = f"Linked prop '{prop_slug}' not found in the_prop_engine/{prop_slug}/"
            (errors if strict_refs else warnings).append(msg)
            resolved["props"][prop_slug] = {"found": False}

    # 4. Motions
    for mot_slug in spec.get("linked_assets", {}).get("motions", []):
        m_dir = os.path.join(MOTION_ENGINE_ROOT, mot_slug)
        m_json = os.path.join(m_dir, f"{mot_slug}.json")
        if os.path.isfile(m_json):
            resolved["motions"][mot_slug] = {
                "found": True,
                "json_path": os.path.relpath(m_json, STUDIO_ROOT),
            }
        else:
            msg = f"Linked motion '{mot_slug}' not found in the_motion_engine/{mot_slug}/"
            (errors if strict_refs else warnings).append(msg)
            resolved["motions"][mot_slug] = {"found": False}

    return resolved, errors, warnings


def validate_spec(spec, strict_refs=False):
    errors = []
    warnings = []

    if not spec.get("title", "").strip():
        errors.append("Missing required field: title")
    if not spec.get("episode_id", "").strip():
        errors.append("Missing required field: episode_id")

    # 1. Clean Cinematic Frame Gate (NO health bars / NO game HUD)
    cb = spec.get("creative_boundaries", {})
    if cb.get("allow_health_bars") is True or cb.get("allow_game_hud") is True:
        errors.append("Clean-frame guardrail violation: health bars and video-game HUD overlays are disabled in this studio (stories, not gameplay).")
    if cb.get("clean_cinematic_frame") is not True:
        errors.append("creative_boundaries.clean_cinematic_frame must be true.")

    # 2. Creative Direction Boundaries
    for key in (
        "nigerian_rooted_not_western_ideology",
        "avoid_preaching_and_grandstanding",
        "avoid_simplistic_heroes_and_villains",
        "avoid_poverty_crime_stereotypes",
    ):
        if cb.get(key) is not True:
            errors.append(f"Master Creative Direction guardrail requires creative_boundaries.{key} = true.")

    # 3. Legal / Defamation / Fictionalization Gate for Real Nigerian Data & Gist
    src = spec.get("source_inspiration", {})
    legal = src.get("fictionalization_and_legal_gate", {})
    if legal.get("commercial_use") is True:
        if legal.get("fictionalize_real_entities") is not True:
            errors.append("Commercial safety gate: fictionalize_real_entities must be true when using real Nigerian news/gist.")
        if legal.get("no_living_public_figures") is not True:
            errors.append("Commercial safety gate: no_living_public_figures must be true.")
        if legal.get("no_real_brand_names") is not True:
            errors.append("Commercial safety gate: no_real_brand_names must be true.")
        if legal.get("avoid_defamation") is not True:
            errors.append("Commercial safety gate: avoid_defamation must be true.")

    if src.get("raw_gist_or_data", "").strip():
        bridge = src.get("dramatization_bridge", {})
        if not bridge.get("human_conflict", "").strip():
            errors.append("When raw_gist_or_data is provided, dramatization_bridge.human_conflict must explain how the data/gist becomes lived human drama (not a lecture).")

    # 4. Storytelling Dimensions Check
    dims = spec.get("creative_direction", {}).get("storytelling_dimensions", {})
    total_dims = sum(len(dims.get(k, [])) for k in ("cultural_storytelling", "social_commentary", "moral_storytelling"))
    if total_dims == 0:
        warnings.append("No storytelling_dimensions specified (cultural_storytelling / social_commentary / moral_storytelling).")

    # 5. Asset Scope Budget Gate
    fp = spec.get("format_and_pacing", {})
    target_dur = float(fp.get("target_duration_s", 60.0))
    wps = float(fp.get("speaking_rate_wps", 2.2))
    min_sil = float(fp.get("min_silence_and_reaction_ratio", 0.18))
    max_locs = int(fp.get("max_locations", 2))
    max_chars = int(fp.get("max_speaking_characters", 3))
    max_line_words = int(fp.get("max_words_per_dialogue_line", 26))

    envs = spec.get("linked_assets", {}).get("environments", [])
    if len(envs) > max_locs:
        errors.append(f"Asset scope overflow: {len(envs)} environments exceeds max_locations={max_locs} for a {target_dur:.0f}s episode.")

    cast = spec.get("cast", [])
    if len(cast) > max_chars:
        errors.append(f"Asset scope overflow: {len(cast)} cast members exceeds max_speaking_characters={max_chars} for a {target_dur:.0f}s episode.")

    # 6. Resolve studio assets
    resolved_assets, asset_errs, asset_warns = resolve_studio_assets(spec, strict_refs=strict_refs)
    errors.extend(asset_errs)
    warnings.extend(asset_warns)

    # 7. Mode B: Shot-by-Shot Pacing, Timing, HUD & Lecture Validation
    shots = spec.get("shots", [])
    metrics = {
        "mode": "production_packet" if shots else "writer_prompt_only",
        "target_duration_s": target_dur,
        "recommended_word_budget_min": int(target_dur * (1.0 - min_sil - 0.12) * wps),
        "recommended_word_budget_max": int(target_dur * (1.0 - min_sil) * wps),
        "hard_word_ceiling": int(target_dur * wps * 1.05),
    }

    if shots:
        total_shot_dur = 0.0
        total_words = 0
        est_speech_s = 0.0
        silent_shots = 0

        for idx, sh in enumerate(shots):
            sid = sh.get("shot_id", f"SHOT_{idx+1:02d}")
            dur = float(sh.get("duration_s", 0.0))
            if dur <= 0:
                errors.append(f"{sid}: duration_s must be > 0.")
            total_shot_dur += dur

            # Check for banned HUD terms anywhere in shot text
            blob = json.dumps(sh).lower()
            for pat in BANNED_HUD_PATTERNS:
                if re.search(pat, blob):
                    errors.append(f"{sid}: banned game-HUD pattern matched ({pat}). Keep frames 100% clean cinema.")

            # Dialogue math + lecture check
            shot_words = 0
            for dl in sh.get("dialogue", []):
                txt = dl.get("text", "")
                wc = count_words(txt)
                shot_words += wc
                if wc > max_line_words:
                    errors.append(f"{sid}: dialogue line by {dl.get('speaker','?')} has {wc} words (exceeds max_words_per_dialogue_line={max_line_words} — risks preachy/rushed delivery).")
                for lpat in LECTURE_PATTERNS:
                    if re.search(lpat, txt.lower()):
                        errors.append(f"{sid}: preachy/textbook data-dump phrasing detected ({lpat}). Show through human conflict instead.")

            if shot_words == 0:
                silent_shots += 1
            total_words += shot_words
            shot_speech_s = shot_words / max(0.5, wps)
            est_speech_s += shot_speech_s
            if shot_speech_s > dur * 1.15:
                errors.append(f"{sid}: dialogue needs ~{shot_speech_s:.1f}s ({shot_words} words) but shot is only {dur:.1f}s.")

            # Check physical animation field presence
            phys = sh.get("physical_animation", {})
            if not phys.get("character_action", "").strip():
                warnings.append(f"{sid}: missing physical_animation.character_action (avoid static character descriptions).")

        if abs(total_shot_dur - target_dur) > 1.5:
            errors.append(f"Duration mismatch: shots sum to {total_shot_dur:.1f}s vs target_duration_s={target_dur:.1f}s (tolerance ±1.5s).")

        if total_words > metrics["hard_word_ceiling"]:
            errors.append(
                f"Word budget overflow: {total_words} spoken words exceeds hard ceiling of {metrics['hard_word_ceiling']} words for {target_dur:.0f}s."
            )

        silence_s = max(0.0, total_shot_dur - est_speech_s)
        silence_ratio = silence_s / max(1.0, total_shot_dur)
        if silence_ratio < min_sil:
            warnings.append(
                f"Low reaction/silence budget: {silence_ratio*100:.1f}% (recommended >= {min_sil*100:.0f}% for PS2 blinks, side-eyes, and physical beats)."
            )

        first_start = float(shots[0].get("start_s", 0.0))
        if first_start > 0.1:
            errors.append(f"First shot must start at 0.0s for an immediate cold-open hook (got {first_start}s).")

        metrics.update({
            "shot_count": len(shots),
            "actual_duration_s": round(total_shot_dur, 2),
            "total_words": total_words,
            "estimated_speech_s": round(est_speech_s, 2),
            "estimated_silence_and_reaction_s": round(silence_s, 2),
            "silence_ratio": round(silence_ratio, 3),
            "silent_reaction_shots": silent_shots,
        })

    return resolved_assets, metrics, errors, warnings


def build_master_writer_prompt(spec, metrics):
    cd = spec["creative_direction"]
    src = spec["source_inspiration"]
    fp = spec["format_and_pacing"]
    lv = spec["language_and_voice"]

    cast_lines = []
    for c in spec.get("cast", []):
        psy = c.get("psychology", {})
        sp = c.get("speech_profile", {})
        cast_lines.append(
            f"- {c.get('name')} ({c.get('role_in_story')}, {c.get('social_status')}): "
            f"personality={psy.get('personality')}; ambition={psy.get('ambition')}; flaw={psy.get('weakness_or_flaw')}; "
            f"speech={int(sp.get('nse_ratio',0.5)*100)}% NSE / {int(sp.get('pidgin_ratio',0.5)*100)}% Pidgin "
            f"({sp.get('regional_flavor')}); shift_trigger={sp.get('register_shift_trigger')}; "
            f"mannerisms={', '.join(c.get('physical_mannerisms', []))}"
        )

    dims = cd.get("storytelling_dimensions", {})
    facts_str = "; ".join(src.get("verified_facts", [])) or "None"
    prompt = (
        f"You are the Head Writer & Director for the Nigerian PS2-Era Animation Universe.\n"
        f"Write a {fp['target_duration_s']:.0f}-second ({fp['aspect_ratio']}, {fp['fps']} fps) animated episode JSON titled "
        f"\"{spec['title']}\" ({spec['episode_id']}).\n\n"
        f"CORE VISION & AESTHETIC:\n"
        f"- {cd['core_vision']}\n"
        f"- Visual style: {cd['aesthetic_lock']}.\n"
        f"- CLEAN CINEMATIC FRAME: ZERO health bars, ZERO minimaps, ZERO video-game HUD or [X] prompts. This is a show/film, not gameplay.\n\n"
        f"REAL NIGERIAN DATA / GIST INSPIRATION ({src.get('source_type')}):\n"
        f"- Raw gist/data: {src.get('raw_gist_or_data') or 'Original Nigerian everyday story'}\n"
        f"- Verified facts: {facts_str}\n"
        f"- Dramatization bridge (SHOW, DON'T LECTURE): {src.get('dramatization_bridge', {}).get('human_conflict')}\n"
        f"- How data appears organically: {src.get('dramatization_bridge', {}).get('how_data_appears_organically')}\n"
        f"- Legal/safety: Fictionalize all real people, politicians, celebrities, and brands. Zero defamation.\n\n"
        f"STORYTELLING DIMENSIONS & BOUNDARIES:\n"
        f"- Cultural: {', '.join(dims.get('cultural_storytelling', [])) or 'Authentic Nigerian identity'}\n"
        f"- Social commentary: {', '.join(dims.get('social_commentary', [])) or 'None'}\n"
        f"- Moral: {', '.join(dims.get('moral_storytelling', [])) or 'Organic consequences'}\n"
        f"- Underlying message (must emerge naturally from events, NEVER preached): {cd.get('underlying_message')}\n"
        f"- Tone balance: {', '.join(cd.get('tone_balance', []))}\n"
        f"- Boundaries: Nigerian-rooted (no imported Western culture-war tropes), no simplistic black-and-white villains, no poverty/crime stereotypes.\n\n"
        f"HARD PACING & ANIMATION MATH:\n"
        f"- Total spoken word budget: {metrics['recommended_word_budget_min']}–{metrics['recommended_word_budget_max']} words "
        f"(HARD CEILING: {metrics['hard_word_ceiling']} words). Reserve >= {int(fp['min_silence_and_reaction_ratio']*100)}% of runtime for silent reactions, blinks, and physical beats.\n"
        f"- Cold-open hook within first {fp['max_hook_end_s']}s.\n"
        f"- Every shot MUST specify real physical animation (anticipation, action, follow-through, alternating-leg walks, Nigerian gestures, object/environment physics) — NEVER static cutout sliding.\n"
        f"- Language: {', '.join(lv.get('primary_languages', []))} with {', '.join(lv.get('indigenous_flavor', [])) or 'natural local'} flavor; "
        f"globally intelligible while 100% authentic; avoid tourist Pidgin clichés.\n\n"
        f"CAST:\n" + ("\n".join(cast_lines) if cast_lines else "- Define up to 3 nuanced Nigerian characters.") + "\n\n"
        f"LINKED STUDIO ASSETS:\n"
        f"- Environments: {', '.join(spec.get('linked_assets', {}).get('environments', [])) or 'Nigerian setting'}\n"
        f"- Props: {', '.join(spec.get('linked_assets', {}).get('props', [])) or 'Everyday Nigerian props'}\n"
        f"- Ending style: {fp.get('ending_style')}\n\n"
        f"OUTPUT: Return valid JSON matching ps2_script_template.json with populated `shots[]` summing to {fp['target_duration_s']:.0f}s."
    )
    return prompt


def compile_shots_and_voice(spec, resolved_assets):
    neg_str = ", ".join(spec.get("negative", []))
    aspect = spec["format_and_pacing"]["aspect_ratio"]
    fps = spec["format_and_pacing"]["fps"]
    cast_by_name = {c.get("name", "").lower(): c for c in spec.get("cast", [])}
    cast_by_id = {c.get("character_id", "").lower(): c for c in spec.get("cast", [])}

    voice_manifest = []
    shot_prompts = []
    line_counter = 1

    for idx, sh in enumerate(spec.get("shots", [])):
        sid = sh.get("shot_id", f"SHOT_{idx+1:02d}")
        dur = float(sh.get("duration_s", 0.0))
        env_slug = sh.get("environment_slug", "")
        env_info = resolved_assets["environments"].get(env_slug, {})
        env_name = env_info.get("name", env_slug or "Nigerian environment")
        phys = sh.get("physical_animation", {})

        # Voice lines
        spoken_summary = []
        for dl in sh.get("dialogue", []):
            spk = dl.get("speaker", "UNKNOWN")
            c_rec = cast_by_name.get(spk.lower()) or cast_by_id.get(spk.lower()) or {}
            sp_prof = c_rec.get("speech_profile", {})
            lid = f"L{line_counter:02d}_{sid}"
            voice_manifest.append({
                "line_id": lid,
                "shot_id": sid,
                "start_s": sh.get("start_s", 0.0),
                "speaker": spk,
                "voice_id": dl.get("voice_id") or sp_prof.get("voice_id", "Charon"),
                "delivery": dl.get("delivery", "natural Nigerian cadence"),
                "register": dl.get("register", "NSE/Pidgin"),
                "text": dl.get("text", ""),
                "pause_after_s": dl.get("pause_after_s", 0.3),
                "suggested_wav": f"audio/{lid.lower()}_{slugify(spk)}.wav",
            })
            spoken_summary.append(f"{spk} ({dl.get('delivery','')}): \"{dl.get('text','')}\"")
            line_counter += 1

        chars_str = ", ".join(sh.get("characters_on_screen", [])) or "environmental shot"
        props_str = ", ".join(sh.get("props_in_shot", []))
        sfx_str = "; ".join(sh.get("sfx", []))

        video_prompt = (
            f"Clean cinematic {aspect} frame, {dur:.1f}s single continuous shot at {fps} fps, NO motion blur, "
            f"authentic 2000-2006 PlayStation 2 3D animation style (low-poly faceted models, matte 256px/512px textures, "
            f"atmospheric retro lighting, zero health bars, zero game HUD). "
            f"Location: {env_name}. Camera: {sh.get('camera', 'medium cinematic shot')}. "
            f"Lighting: {sh.get('lighting_and_atmosphere', 'warm atmospheric Nigerian light')}. "
            f"Characters on screen: {chars_str}. "
            + (f"Props: {props_str}. " if props_str else "")
            + f"Physical animation (anticipation, action, follow-through): {phys.get('character_action', '')}. "
            + (f"Object & environment physics: {phys.get('object_and_env_physics', '')}. " if phys.get("object_and_env_physics") else "")
            + (f"Acting/dialogue beat: {' | '.join(spoken_summary)}. " if spoken_summary else "Silent reaction / atmospheric beat. ")
            + (f"Audio/SFX cue: {sfx_str}." if sfx_str else "")
        ).strip()

        keyframe_prompt = (
            f"Clean cinematic {aspect} still frame, authentic 2000-2006 PlayStation 2 3D game cutscene aesthetic, "
            f"low-poly 3D characters, matte 256px/512px textures, zero health bars, zero HUD, zero modern photorealism. "
            f"Set: {env_name}. Camera: {sh.get('camera', 'medium shot')}. "
            f"Characters: {chars_str}. Moment: {phys.get('character_action', '')}. "
            f"Lighting: {sh.get('lighting_and_atmosphere', 'atmospheric Nigerian light')}."
        ).strip()

        shot_prompts.append({
            "shot_id": sid,
            "start_s": sh.get("start_s", 0.0),
            "end_s": sh.get("end_s", 0.0),
            "duration_s": dur,
            "shot_purpose": sh.get("shot_purpose", ""),
            "environment_slug": env_slug,
            "environment_plate": env_info.get("establishing_shot"),
            "characters_on_screen": sh.get("characters_on_screen", []),
            "video_prompt": video_prompt,
            "keyframe_prompt": keyframe_prompt,
            "negative_prompt": neg_str,
            "transition_out": sh.get("transition_out", "hard_cut"),
        })

    return voice_manifest, shot_prompts


def build_recommended_assets(spec, resolved_assets, voice_manifest):
    """Dynamically scan the script (cast, environments, props_in_shot, physical actions, audio/SFX)
    and build a studio asset recommendation manifest (Ready vs. Missing per engine)."""
    shots = spec.get("shots", [])

    # 1. Characters (from cast[] + any characters_on_screen[])
    char_appearances = {}
    for sh in shots:
        for ch in sh.get("characters_on_screen", []):
            key = slugify(ch)
            char_appearances[key] = char_appearances.get(key, 0) + 1

    rec_chars = []
    seen_char_slugs = set()
    for c in spec.get("cast", []):
        cslug = c.get("character_slug") or slugify(c.get("name", ""))
        seen_char_slugs.add(cslug)
        info = resolved_assets["characters"].get(cslug, {})
        found = bool(info.get("found"))
        has_sheet = bool(info.get("sheets"))
        status = "ready" if (found and has_sheet) else ("needs_sheet" if found else "create_in_character_engine")
        rec_chars.append({
            "name": c.get("name", cslug),
            "slug": cslug,
            "role": c.get("role_in_story", ""),
            "shot_appearances": char_appearances.get(slugify(c.get("name", cslug)), 0),
            "status": status,
            "target_engine": "the_character_engine",
            "existing_path": info.get("json_path"),
            "existing_sheets": info.get("sheets", []),
            "action_needed": "Ready to use" if status == "ready" else (
                f"Generate turnaround sheet for '{cslug}' in the_character_engine/{cslug}/pics/"
                if status == "needs_sheet"
                else f"Create '{cslug}.json' in the_character_engine/ and compile with ps2_compile.py"
            ),
        })

    # 2. Environments (from linked_assets.environments + every shot.environment_slug)
    env_appearances = {}
    for sh in shots:
        es = sh.get("environment_slug", "").strip()
        if es:
            env_appearances[es] = env_appearances.get(es, 0) + 1
    all_envs = list(dict.fromkeys(list(spec.get("linked_assets", {}).get("environments", [])) + list(env_appearances.keys())))
    rec_envs = []
    for es in all_envs:
        info = resolved_assets["environments"].get(es, {})
        found = bool(info.get("found"))
        has_plate = bool(info.get("establishing_shot"))
        status = "ready" if (found and has_plate) else ("needs_plate" if found else "create_in_environment_engine")
        rec_envs.append({
            "slug": es,
            "shot_appearances": env_appearances.get(es, 0),
            "status": status,
            "target_engine": "the_environment_asset",
            "existing_path": info.get("json_path"),
            "establishing_shot": info.get("establishing_shot"),
            "action_needed": "Ready to use" if status == "ready" else (
                f"Generate establishing_shot.jpg in the_environment_asset/{es}/pics/"
                if status == "needs_plate"
                else f"Create '{es}.json' in the_environment_asset/ and compile with ps2_env_compile.py"
            ),
        })

    # 3. Props (dynamically extracted from linked_assets.props + every shot.props_in_shot[])
    prop_counts = {}
    prop_labels = {}
    for p in spec.get("linked_assets", {}).get("props", []):
        ps = slugify(p)
        prop_counts[ps] = prop_counts.get(ps, 0)
        prop_labels[ps] = p
    for sh in shots:
        for p in sh.get("props_in_shot", []):
            ps = slugify(p)
            prop_counts[ps] = prop_counts.get(ps, 0) + 1
            prop_labels.setdefault(ps, p)

    rec_props = []
    for ps, cnt in sorted(prop_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        info = resolved_assets["props"].get(ps, {})
        found = bool(info.get("found")) or os.path.isfile(os.path.join(PROP_ENGINE_ROOT, ps, f"{ps}.json"))
        priority = "hero_prop" if cnt >= 2 else "supporting_prop"
        rec_props.append({
            "name": prop_labels[ps],
            "slug": ps,
            "priority": priority,
            "shot_appearances": cnt,
            "status": "ready" if found else "create_in_prop_engine",
            "target_engine": "the_prop_engine",
            "action_needed": "Ready to use" if found else f"Create '{ps}.json' in the_prop_engine/ and compile with ps2_prop_compile.py",
        })

    # 4. Motions & Physics Cues (dynamically extracted from linked motions + complex shot physics)
    rec_motions = []
    for ms in spec.get("linked_assets", {}).get("motions", []):
        info = resolved_assets["motions"].get(ms, {})
        found = bool(info.get("found"))
        rec_motions.append({
            "slug": ms,
            "status": "ready" if found else "create_in_motion_engine",
            "target_engine": "the_motion_engine",
            "action_needed": "Ready to use" if found else f"Create '{ms}.json' in the_motion_engine/ and compile with ps2_motion_compile.py",
        })
    for sh in shots:
        phys = sh.get("physical_animation", {})
        env_phys = phys.get("object_and_env_physics", "").strip()
        if env_phys and any(k in env_phys.lower() for k in ("wind", "dust", "water", "rain", "suspension", "wheel", "door", "smoke", "toss", "catch")):
            rec_motions.append({
                "shot_id": sh.get("shot_id"),
                "suggested_slug": f"{spec['slug']}_{slugify(sh.get('shot_id'))}_motion",
                "physics_summary": env_phys,
                "status": "recommended_motion_spec",
                "target_engine": "the_motion_engine",
                "action_needed": f"Optional: create motion spec for {sh.get('shot_id')} physics ({env_phys[:80]})",
            })

    # 5. Audio, Voice & SFX Requirements
    unique_sfx = list(dict.fromkeys(
        list(spec.get("sound_design", {}).get("signature_sfx_palette", []))
        + [s for sh in shots for s in sh.get("sfx", [])]
    ))
    rec_audio = {
        "voice_lines_to_generate": len(voice_manifest),
        "unique_voices": sorted(list({v["voice_id"] for v in voice_manifest})),
        "ambience_bed": spec.get("sound_design", {}).get("ambience_bed", ""),
        "music_cue_style": spec.get("sound_design", {}).get("music_cue_style", ""),
        "sfx_needed": unique_sfx,
    }

    summary = {
        "characters_ready": sum(1 for x in rec_chars if x["status"] == "ready"),
        "characters_missing": sum(1 for x in rec_chars if x["status"] != "ready"),
        "environments_ready": sum(1 for x in rec_envs if x["status"] == "ready"),
        "environments_missing": sum(1 for x in rec_envs if x["status"] != "ready"),
        "props_ready": sum(1 for x in rec_props if x["status"] == "ready"),
        "props_missing": sum(1 for x in rec_props if x["status"] != "ready"),
        "physics_motion_cues": len(rec_motions),
        "voice_lines_needed": len(voice_manifest),
        "sfx_cues_needed": len(unique_sfx),
    }

    return {
        "summary": summary,
        "characters": rec_chars,
        "environments": rec_envs,
        "props": rec_props,
        "motions_and_physics": rec_motions,
        "audio": rec_audio,
    }


def render_markdown_script(spec, metrics, voice_manifest, resolved_assets):
    cd = spec["creative_direction"]
    src = spec["source_inspiration"]
    fp = spec["format_and_pacing"]
    dims = cd.get("storytelling_dimensions", {})

    lines = [
        f"# {spec['episode_id']} — {spec['title']}",
        "",
        f"**Series:** {spec.get('series_arc')} (Part {spec.get('part_number', 1)}/{spec.get('total_parts', 1)})  ",
        f"**Format:** `{fp['aspect_ratio']}` · `{fp['target_duration_s']:.0f}s` · `{fp['fps']} fps` · **Clean Cinematic Frame (Zero Game HUD / Health Bars)**  ",
        f"**Theme / Message:** {cd.get('underlying_message')} *(organic through events, never preached)*",
        "",
        "## Storytelling Dimensions",
        f"- **Cultural:** {', '.join(dims.get('cultural_storytelling', [])) or '—'}",
        f"- **Social Commentary:** {', '.join(dims.get('social_commentary', [])) or '—'}",
        f"- **Moral:** {', '.join(dims.get('moral_storytelling', [])) or '—'}",
        "",
        "## Real Nigerian Data / Gist Source",
        f"- **Type:** `{src.get('source_type')}`",
        f"- **Raw Gist / Data:** {src.get('raw_gist_or_data') or 'Original story'}",
        f"- **Dramatization Bridge:** {src.get('dramatization_bridge', {}).get('human_conflict') or '—'}",
        "",
        "## Pacing & Timing Verification",
    ]
    if metrics.get("mode") == "production_packet":
        lines.extend([
            f"- **Shots:** `{metrics['shot_count']}` · **Duration:** `{metrics['actual_duration_s']}s` / `{metrics['target_duration_s']}s`",
            f"- **Spoken Words:** `{metrics['total_words']}` (Budget: `{metrics['recommended_word_budget_min']}–{metrics['recommended_word_budget_max']}`, Hard Ceiling: `{metrics['hard_word_ceiling']}`)",
            f"- **Speech vs. Silence/Reaction:** `{metrics['estimated_speech_s']}s` speech · `{metrics['estimated_silence_and_reaction_s']}s` silence/reactions (`{metrics['silence_ratio']*100:.1f}%`)",
        ])
    else:
        lines.append(f"- **Mode:** Writer Prompt Ready (`shots[]` empty — recommended budget `{metrics['recommended_word_budget_min']}–{metrics['recommended_word_budget_max']}` words)")

    lines.extend(["", "## Cast"])
    for c in spec.get("cast", []):
        psy = c.get("psychology", {})
        sp = c.get("speech_profile", {})
        lines.append(
            f"- **{c.get('name')}** (`{c.get('role_in_story')}`, {c.get('social_status')}) — "
            f"{psy.get('personality')}. *Flaw:* {psy.get('weakness_or_flaw')}. "
            f"*Voice:* `{sp.get('voice_id')}` ({int(sp.get('nse_ratio',0)*100)}% NSE / {int(sp.get('pidgin_ratio',0)*100)}% Pidgin)."
        )

    if spec.get("shots"):
        lines.extend(["", "## Shot-by-Shot Animation Script", ""])
        for sh in spec["shots"]:
            phys = sh.get("physical_animation", {})
            lines.append(f"### {sh.get('shot_id')} (`{sh.get('start_s')}s – {sh.get('end_s')}s` · `{sh.get('duration_s')}s`) — {sh.get('shot_purpose')}")
            lines.append(f"- **Camera:** {sh.get('camera')} · **Set:** `{sh.get('environment_slug')}`")
            lines.append(f"- **Physical Animation:** {phys.get('character_action')}")
            if phys.get("object_and_env_physics"):
                lines.append(f"- **Object/Env Physics:** {phys.get('object_and_env_physics')}")
            if sh.get("sfx"):
                lines.append(f"- **SFX:** {'; '.join(sh.get('sfx'))}")
            for dl in sh.get("dialogue", []):
                lines.append(f"- **{dl.get('speaker')}** *({dl.get('delivery')})*: \"{dl.get('text')}\"")
            lines.append("")

    if voice_manifest:
        lines.extend(["## Voice Batch Manifest (`gemini-api tts`)", ""])
        lines.append("| Line ID | Shot | Speaker | Voice | Delivery | Text |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
        for v in voice_manifest:
            lines.append(f"| `{v['line_id']}` | `{v['shot_id']}` | {v['speaker']} | `{v['voice_id']}` | {v['delivery']} | {v['text']} |")

    lines.extend([
        "",
        "## Files",
        f"- Source Spec: [{spec['slug']}.json]({spec['slug']}.json)",
        f"- Compiled Production Packet: [{spec['slug']}.compiled.json]({spec['slug']}.compiled.json)",
        "",
    ])
    return "\n".join(lines)


def compile_script(input_path, strict_refs=False, write_output=True):
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        template = json.load(f)
    with open(input_path, "r", encoding="utf-8") as f:
        user_spec = json.load(f)

    spec = deep_merge(template, user_spec)
    if not spec.get("slug"):
        spec["slug"] = slugify(spec.get("title") or spec.get("episode_id"))

    resolved_assets, metrics, errors, warnings = validate_spec(spec, strict_refs=strict_refs)
    if errors:
        return {"ok": False, "errors": errors, "warnings": warnings, "metrics": metrics}

    master_writer_prompt = build_master_writer_prompt(spec, metrics)
    voice_manifest, shot_prompts = compile_shots_and_voice(spec, resolved_assets)
    recommended_assets = build_recommended_assets(spec, resolved_assets, voice_manifest)

    compiled = {
        "schema_version": spec["schema_version"],
        "episode_id": spec["episode_id"],
        "title": spec["title"],
        "slug": spec["slug"],
        "metrics": metrics,
        "warnings": warnings,
        "resolved_assets": resolved_assets,
        "recommended_assets": recommended_assets,
        "prompts": {
            "master_writer_prompt": master_writer_prompt,
            "negative_prompt": ", ".join(spec.get("negative", [])),
        },
        "voice_batch_manifest": voice_manifest,
        "shot_prompts": shot_prompts,
    }

    if write_output:
        ep_dir = os.path.join(ENGINE_ROOT, spec["slug"])
        os.makedirs(os.path.join(ep_dir, "audio"), exist_ok=True)
        os.makedirs(os.path.join(ep_dir, "renders"), exist_ok=True)

        spec_out = os.path.join(ep_dir, f"{spec['slug']}.json")
        if os.path.abspath(input_path) != os.path.abspath(spec_out):
            with open(spec_out, "w", encoding="utf-8") as f:
                json.dump(user_spec, f, indent=2, ensure_ascii=False)

        comp_out = os.path.join(ep_dir, f"{spec['slug']}.compiled.json")
        with open(comp_out, "w", encoding="utf-8") as f:
            json.dump(compiled, f, indent=2, ensure_ascii=False)

        readme_out = os.path.join(ep_dir, "README.md")
        with open(readme_out, "w", encoding="utf-8") as f:
            f.write(render_markdown_script(spec, metrics, voice_manifest, resolved_assets))

        compiled["output_dir"] = os.path.relpath(ep_dir, STUDIO_ROOT)

        # Auto-export compiled shots, bundled assets & upload packet to studio-level series/ folder
        if shot_prompts:
            ep_tag = f"{slugify(spec['episode_id'])}_{spec['slug']}"
            s_folder = str(spec.get("series_folder", "")).strip()
            s_season = str(spec.get("season", "")).strip()
            if s_folder and s_season:
                series_ep_dir = os.path.join(SERIES_ROOT, s_folder, s_season, ep_tag)
            elif s_folder:
                series_ep_dir = os.path.join(SERIES_ROOT, s_folder, ep_tag)
            else:
                series_ep_dir = os.path.join(SERIES_ROOT, ep_tag)

            shots_dir = os.path.join(series_ep_dir, "shots")
            audio_dir = os.path.join(series_ep_dir, "audio")
            upload_dir = os.path.join(series_ep_dir, "final_upload")
            assets_dir = os.path.join(series_ep_dir, "assets")
            os.makedirs(shots_dir, exist_ok=True)
            os.makedirs(audio_dir, exist_ok=True)
            os.makedirs(upload_dir, exist_ok=True)
            os.makedirs(os.path.join(assets_dir, "characters"), exist_ok=True)
            os.makedirs(os.path.join(assets_dir, "environments"), exist_ok=True)
            os.makedirs(os.path.join(assets_dir, "props"), exist_ok=True)
            os.makedirs(os.path.join(assets_dir, "motions"), exist_ok=True)

            # Bundle all ready studio assets needed for this episode directly into assets/
            bundled_files = []
            for cslug, cinfo in resolved_assets["characters"].items():
                if cinfo.get("found"):
                    c_dst = os.path.join(assets_dir, "characters", cslug)
                    os.makedirs(c_dst, exist_ok=True)
                    src_j = os.path.join(STUDIO_ROOT, cinfo["json_path"])
                    if os.path.isfile(src_j):
                        shutil.copy2(src_j, os.path.join(c_dst, os.path.basename(src_j)))
                        bundled_files.append(os.path.relpath(os.path.join(c_dst, os.path.basename(src_j)), series_ep_dir))
                    for spath in cinfo.get("sheets", []):
                        src_img = os.path.join(STUDIO_ROOT, spath)
                        if os.path.isfile(src_img):
                            shutil.copy2(src_img, os.path.join(c_dst, os.path.basename(src_img)))
                            bundled_files.append(os.path.relpath(os.path.join(c_dst, os.path.basename(src_img)), series_ep_dir))

            for eslug, einfo in resolved_assets["environments"].items():
                if einfo.get("found"):
                    e_dst = os.path.join(assets_dir, "environments", eslug)
                    os.makedirs(e_dst, exist_ok=True)
                    src_j = os.path.join(STUDIO_ROOT, einfo["json_path"])
                    if os.path.isfile(src_j):
                        shutil.copy2(src_j, os.path.join(e_dst, os.path.basename(src_j)))
                        bundled_files.append(os.path.relpath(os.path.join(e_dst, os.path.basename(src_j)), series_ep_dir))
                    if einfo.get("establishing_shot"):
                        src_img = os.path.join(STUDIO_ROOT, einfo["establishing_shot"])
                        if os.path.isfile(src_img):
                            shutil.copy2(src_img, os.path.join(e_dst, os.path.basename(src_img)))
                            bundled_files.append(os.path.relpath(os.path.join(e_dst, os.path.basename(src_img)), series_ep_dir))

            for pslug, pinfo in resolved_assets["props"].items():
                if pinfo.get("found"):
                    p_dst = os.path.join(assets_dir, "props", pslug)
                    os.makedirs(p_dst, exist_ok=True)
                    src_j = os.path.join(STUDIO_ROOT, pinfo["json_path"])
                    if os.path.isfile(src_j):
                        shutil.copy2(src_j, os.path.join(p_dst, os.path.basename(src_j)))
                        bundled_files.append(os.path.relpath(os.path.join(p_dst, os.path.basename(src_j)), series_ep_dir))
                    pics_dir = os.path.join(PROP_ENGINE_ROOT, pslug, "pics")
                    if os.path.isdir(pics_dir):
                        for pf in sorted(os.listdir(pics_dir)):
                            if pf.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                                shutil.copy2(os.path.join(pics_dir, pf), os.path.join(p_dst, pf))
                                bundled_files.append(os.path.relpath(os.path.join(p_dst, pf), series_ep_dir))

            for mslug, minfo in resolved_assets["motions"].items():
                if minfo.get("found"):
                    m_dst = os.path.join(assets_dir, "motions", mslug)
                    os.makedirs(m_dst, exist_ok=True)
                    src_j = os.path.join(STUDIO_ROOT, minfo["json_path"])
                    if os.path.isfile(src_j):
                        shutil.copy2(src_j, os.path.join(m_dst, os.path.basename(src_j)))
                        bundled_files.append(os.path.relpath(os.path.join(m_dst, os.path.basename(src_j)), series_ep_dir))

            compiled["bundled_assets_count"] = len(bundled_files)

            for sp in shot_prompts:
                shot_file = os.path.join(shots_dir, f"{sp['shot_id'].lower()}.json")
                with open(shot_file, "w", encoding="utf-8") as f:
                    json.dump(sp, f, indent=2, ensure_ascii=False)

            with open(os.path.join(shots_dir, "all_shots.json"), "w", encoding="utf-8") as f:
                json.dump(shot_prompts, f, indent=2, ensure_ascii=False)

            with open(os.path.join(audio_dir, "voice_batch_manifest.json"), "w", encoding="utf-8") as f:
                json.dump(voice_manifest, f, indent=2, ensure_ascii=False)

            with open(os.path.join(series_ep_dir, "recommended_assets.json"), "w", encoding="utf-8") as f:
                json.dump(recommended_assets, f, indent=2, ensure_ascii=False)

            s_sum = recommended_assets["summary"]
            asset_md = [
                f"# {spec['episode_id']} — {spec['title']} (Upload Packet & Asset Recommendations)",
                "",
                f"- **Format:** `{spec['format_and_pacing']['aspect_ratio']}` · `{metrics['actual_duration_s']}s` · `{spec['format_and_pacing']['fps']} fps` · Clean Cinematic Frame (Zero Game HUD)",
                f"- **Compiled Shots:** `shots/` (`{len(shot_prompts)}` shot JSONs + `all_shots.json`)",
                f"- **Voice Manifest:** `audio/voice_batch_manifest.json` (`{len(voice_manifest)}` lines)",
                f"- **Dynamic Asset Manifest:** [recommended_assets.json](recommended_assets.json)",
                f"- **Final Render for Upload:** drop final edited MP4 into `final_upload/`",
                f"- **Full Script:** [the_script_engine/{spec['slug']}/README.md](../../the_script_engine/{spec['slug']}/README.md)",
                "",
                "## Dynamically Recommended Assets for This Episode",
                f"Summary: **{s_sum['characters_ready']} ready / {s_sum['characters_missing']} missing characters** · "
                f"**{s_sum['environments_ready']} ready / {s_sum['environments_missing']} missing environments** · "
                f"**{s_sum['props_ready']} ready / {s_sum['props_missing']} missing props** · "
                f"**{s_sum['physics_motion_cues']} physics/motion cues** · "
                f"**{s_sum['voice_lines_needed']} voice lines** · **{s_sum['sfx_cues_needed']} SFX cues**.",
                "",
                "### Characters (`the_character_engine/`)",
            ]
            for c in recommended_assets["characters"]:
                chk = "x" if c["status"] == "ready" else " "
                asset_md.append(f"- [{chk}] **{c['name']}** (`{c['slug']}`, {c['shot_appearances']} shots) — {c['action_needed']}")

            asset_md.extend(["", "### Environments (`the_environment_asset/`)"])
            for e in recommended_assets["environments"]:
                chk = "x" if e["status"] == "ready" else " "
                asset_md.append(f"- [{chk}] **`{e['slug']}`** ({e['shot_appearances']} shots) — {e['action_needed']}")

            asset_md.extend(["", "### Props (`the_prop_engine/`)"])
            for p in recommended_assets["props"]:
                chk = "x" if p["status"] == "ready" else " "
                asset_md.append(f"- [{chk}] **{p['name']}** (`{p['priority']}`, {p['shot_appearances']} shots) — {p['action_needed']}")

            if recommended_assets["motions_and_physics"]:
                asset_md.extend(["", "### Physics & Motion Cues (`the_motion_engine/`)"])
                for m in recommended_assets["motions_and_physics"]:
                    chk = "x" if m["status"] == "ready" else " "
                    label = m.get("shot_id") or m.get("slug")
                    asset_md.append(f"- [{chk}] **`{label}`** — {m['action_needed']}")

            aud = recommended_assets["audio"]
            asset_md.extend([
                "",
                "### Audio, Voices & SFX",
                f"- [ ] **Voices ({aud['voice_lines_to_generate']} lines):** {', '.join(aud['unique_voices'])}",
                f"- [ ] **Ambience Bed:** {aud['ambience_bed']}",
                f"- [ ] **Music Cue:** {aud['music_cue_style']}",
                f"- [ ] **SFX ({len(aud['sfx_needed'])}):** {', '.join(aud['sfx_needed'])}",
                "",
            ])

            series_readme = os.path.join(series_ep_dir, "README.md")
            with open(series_readme, "w", encoding="utf-8") as f:
                f.write("\n".join(asset_md))

            compiled["series_upload_dir"] = os.path.relpath(series_ep_dir, STUDIO_ROOT)

    return {"ok": True, "compiled": compiled, "warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description="Compile a Nigerian PS2-Era Animation Script JSON.")
    parser.add_argument("input_json", help="Path to episode JSON spec")
    parser.add_argument("--strict-refs", action="store_true", help="Fail if any linked studio asset is missing on disk")
    parser.add_argument("--no-write", action="store_true", help="Validate and print without writing output files")
    args = parser.parse_args()

    res = compile_script(args.input_json, strict_refs=args.strict_refs, write_output=not args.no_write)
    if not res["ok"]:
        print("COMPILE BLOCKED — GUARDRAIL ERRORS:", file=sys.stderr)
        for e in res["errors"]:
            print(f"  [ERROR] {e}", file=sys.stderr)
        for w in res["warnings"]:
            print(f"  [WARN]  {w}", file=sys.stderr)
        sys.exit(1)

    if res["warnings"]:
        for w in res["warnings"]:
            print(f"[WARN] {w}", file=sys.stderr)

    print(json.dumps({
        "status": "OK",
        "episode_id": res["compiled"]["episode_id"],
        "slug": res["compiled"]["slug"],
        "output_dir": res["compiled"].get("output_dir"),
        "series_upload_dir": res["compiled"].get("series_upload_dir"),
        "metrics": res["compiled"]["metrics"],
        "recommended_assets_summary": res["compiled"]["recommended_assets"]["summary"],
        "voice_lines": len(res["compiled"]["voice_batch_manifest"]),
        "shot_prompts": len(res["compiled"]["shot_prompts"]),
    }, indent=2))


if __name__ == "__main__":
    main()
