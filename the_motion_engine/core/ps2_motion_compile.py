#!/usr/bin/env python3
"""PS2+ character motion, gesture & environmental-interaction compiler (v2.0).

Usage:
  python3 the_motion_engine/core/ps2_motion_compile.py motion.json [--strict-refs]

Merges your motion file over ps2_motion_template.json, validates it (enums,
duration drift warnings, adult/public-figure/consent gates for real pose/reaction
references), auto-links the character from the_character_engine/<slug>/ if set,
auto-creates the_motion_engine/<motion_name>/ + pics/ + README.md, and compiles:
  - micro_77_token_safe (hard-capped <= 77 est. tokens)
  - short / medium
  - long_video_prompt (full timestamped PS2+ video motion + physics + audio prompt)
  - keyframe_pose_prompt (static starting-frame prompt for the initial pose/reaction)
  - negative_prompt, reference_manifest, timeline_beats, warnings, stats, drift_checklist
"""
import argparse
import copy
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MOTION_ROOT = os.path.dirname(HERE)
STUDIO_ROOT = os.path.dirname(MOTION_ROOT)
CHAR_ENGINE_ROOT = os.path.join(STUDIO_ROOT, "the_character_engine")

CATEGORIES = {"idle", "locomotion", "dialogue_reaction", "action_combat", "comedic_beat", "environmental_reaction"}
MOTION_TIERS = {"authentic_2001_rigid", "upgraded_ps2_plus"}
SOURCE_TYPES = {"original_preset", "self_recorded", "consenting_adult_real", "licensed_stock", "synthetic_mannequin"}
REAL_SOURCES = {"self_recorded", "consenting_adult_real", "licensed_stock"}
REF_MODES = {"none_preset", "pose_image", "reaction_video"}
WIND_STRENGTHS = {"none", "light_breeze", "medium_gust", "strong_wind"}
WATER_EVENTS = {"none", "puddle_splash", "steady_rain", "water_drip"}
ERA = {
    "early_2000_2002": "early PS2 (2000-2002)",
    "mid_2003_2004": "mid PS2 (2003-2004)",
    "late_2005_2006": "late PS2 (2005-2006)",
}
GESTURE_PRESETS = {
    "street_talk_hand_chop": "broad rhythmic forearm hand-chops on emphasized words, slight torso lean-in, expressive low-poly head bobs",
    "unbothered_chin_nod": "calm slow chin-nod upward, relaxed broad shoulders, minimal cool hand shift",
    "suspicious_side_eye": "sharp head turn with narrowed painted eyes and raised brow, torso angled half-away in guarded stance",
    "broad_palm_shrug": "both forearms lifting into a wide open-palm PS2 shrug with head tilt and dry expression",
    "walk_in_and_stop": "two brisk PS2 steps forward with subtle retro weight bob, snappy stop into idle stance facing camera",
    "lean_in_confrontation": "chest-forward step and stiff shoulder square-up, pointed flat-hand gesture toward camera",
    "laugh_and_head_shake": "quick shoulder-bob chuckle, slight dry head shake, one hand waving dismissively",
    "startled_recoil": "snappy half-step back, forearms raised defensively in front of chest, wide-eyed brow raise",
    "custom": "",
}
MOTION_TIER_RULES = {
    "authentic_2001_rigid": (
        "strict 2001 PS2 rigid animation: canned loops, slight foot sliding on turns, completely frozen upper face, "
        "2-to-3-shape mouth flap, zero cloth or hair physics, mechanical 0.15s pose snaps, 30 fps no motion blur"
    ),
    "upgraded_ps2_plus": (
        "upgraded PS2+ cutscene animation: keeps 100% authentic 2003 low-poly faceted mesh, matte 256px/512px textures, "
        "30 fps unblurred crispness, and chunky hand grammar, upgraded with snappy comedic/dramatic gesture timing, "
        "clean foot planting, expressive low-poly brow/eye reactions, and tight 4-to-5-shape audio-synced mouth-flap lip-sync"
    ),
}


def strip_hints(o):
    if isinstance(o, dict):
        return {k: strip_hints(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, list):
        return [strip_hints(x) for x in o]
    return o


def merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    return out


def g(d, path, default=""):
    cur = d
    for k in path.split("."):
        if isinstance(cur, dict) and k in cur and cur[k] is not None:
            cur = cur[k]
        else:
            return default
    return cur


def human(s):
    return str(s).replace("_", " ")


def j(*parts, sep=", "):
    return sep.join(str(p).strip() for p in parts if p not in ("", None, [], {}))


def est_tokens(text):
    return math.ceil(len(text.split()) * 1.35) if text else 0


def motion_slug(m, fallback_stem="motion"):
    raw = g(m, "meta.name") or g(m, "meta.motion_id") or fallback_stem
    slug = re.sub(r"[^a-z0-9]+", "_", str(raw).strip().lower()).strip("_")
    return slug or fallback_stem


def load_merged(motion):
    with open(os.path.join(HERE, "ps2_motion_template.json")) as f:
        tmpl = strip_hints(json.load(f))
    return merge(tmpl, strip_hints(motion))


def load_linked_character(m):
    """Auto-load character locks & approved sheet from the_character_engine/<slug>/."""
    slug = g(m, "character_link.character_slug")
    info = {"slug": slug, "summary": g(m, "character_link.character_summary_override"), "sheet": g(m, "character_link.character_sheet_override")}
    if not slug:
        return info
    char_dir = os.path.join(CHAR_ENGINE_ROOT, slug)
    char_json = os.path.join(char_dir, f"{slug}.json")
    if os.path.exists(char_json):
        with open(char_json) as f:
            c = strip_hints(json.load(f))
        if not info["summary"]:
            locks = "; ".join(g(c, "consistency.identity_lock_tokens", []))
            skin = g(c, "skin.tone_description")
            hair_c = human(g(c, "hair.construction", "solid_sculpted_chunk"))
            info["summary"] = j(locks, skin, f"hair built as {hair_c}")
        if not info["sheet"]:
            cand = os.path.join(char_dir, "pics", f"{slug}_character_sheet.jpg")
            if os.path.exists(cand):
                info["sheet"] = os.path.relpath(cand, STUDIO_ROOT)
    return info


def manifest(m, char_info=None):
    items = []
    ci = char_info or load_linked_character(m)
    if ci.get("sheet"):
        items.append({"slot": "character_sheet", "role": "target PS2 character identity, outfit and style lock", "file": ci["sheet"]})
    mode = g(m, "pose_and_reaction_reference.mode")
    role = "pose/gesture/reaction transfer ONLY (ignore reference identity & clothes)"
    for i, fpath in enumerate(g(m, "pose_and_reaction_reference.reference_files", []), 1):
        prefix = "reaction_vid" if mode == "reaction_video" else "pose"
        items.append({"slot": f"{prefix}_{i}", "role": role, "file": fpath})
    return items


def validate(m, base_dir=HERE, strict_refs=False):
    errs = []
    warnings = []
    char_info = load_linked_character(m)

    for path in ["meta.motion_id", "meta.name", "body_and_gestures.primary_action"]:
        if g(m, path) in ("", None):
            errs.append(f"missing required field: {path}")

    for field, valid in [
        ("meta.category", CATEGORIES),
        ("meta.motion_tier", MOTION_TIERS),
        ("meta.era_variant", ERA),
        ("safety_and_rights.source_type", SOURCE_TYPES),
        ("pose_and_reaction_reference.mode", REF_MODES),
        ("body_and_gestures.gesture_preset", set(GESTURE_PRESETS.keys())),
        ("environmental_interaction.wind.strength", WIND_STRENGTHS),
        ("environmental_interaction.water_and_wetness.event", WATER_EVENTS),
    ]:
        val = g(m, field)
        if val and val not in valid:
            errs.append(f"invalid {field}: '{val}' (expected one of {', '.join(sorted(valid))})")

    strength = g(m, "pose_and_reaction_reference.strength", None)
    if strength is not None and (isinstance(strength, bool) or not isinstance(strength, (int, float)) or not (0.0 <= float(strength) <= 1.0)):
        errs.append(f"pose_and_reaction_reference.strength must be between 0.0 and 1.0 (got {strength!r})")

    dur = g(m, "camera_and_timing.duration_sec", 6)
    if isinstance(dur, bool) or not isinstance(dur, (int, float)) or not (2 <= dur <= 15):
        errs.append(f"camera_and_timing.duration_sec must be between 2 and 15 seconds (got {dur!r})")
    elif dur > 8:
        warnings.append(
            f"duration_sec={dur}s exceeds 8s: AI video models tend to drift out of PS2 style past 6-8s; consider splitting into 4-6s cutscene shots"
        )

    # Safety & rights gates for real pose/reaction references
    st = g(m, "safety_and_rights.source_type")
    mode = g(m, "pose_and_reaction_reference.mode")
    if g(m, "safety_and_rights.is_adult") is not True:
        errs.append("motion subjects must be adults (is_adult must be true)")
    if g(m, "safety_and_rights.public_figure") is True:
        errs.append("public figures are blocked for pose/reaction likeness references")
    if st in REAL_SOURCES and g(m, "safety_and_rights.consent_confirmed") is not True:
        errs.append("real-person pose/reaction reference needs consent_confirmed = true")
    if mode in ("pose_image", "reaction_video") and not g(m, "pose_and_reaction_reference.reference_files", []):
        errs.append(f"mode '{mode}' requires at least one file in pose_and_reaction_reference.reference_files")

    # Camera perspective validation gates (1-seeing-1, 1-seeing-2, 1-seeing-3, POV & 180-degree rule)
    PERSPECTIVE_MODES = {"group_master", "ots_1_seeing_1", "ots_1_seeing_2", "ots_1_seeing_3", "pov_1_seeing_2", "pov_1_seeing_3"}
    OBSERVER_SIDES = {"left", "right"}
    BG_SECTORS = {"bar_counter", "tall_windows", "tv_ac_corner", "reverse_room"}
    cp = g(m, "camera_perspective", {}) or {}
    pmode = cp.get("mode", "group_master")
    if pmode not in PERSPECTIVE_MODES:
        errs.append(f"invalid camera_perspective.mode: '{pmode}'")
    pside = cp.get("observer_screen_side", "left")
    if pside not in OBSERVER_SIDES:
        errs.append(f"invalid camera_perspective.observer_screen_side: '{pside}'")
    psec = cp.get("background_sector", "bar_counter")
    if psec not in BG_SECTORS:
        errs.append(f"invalid camera_perspective.background_sector: '{psec}'")
    if pmode != "group_master":
        obs = (cp.get("observer_character_slug") or "").strip()
        tgts = [t.strip() for t in (cp.get("target_character_slugs") or []) if t.strip()]
        if not obs:
            errs.append(f"camera_perspective.mode '{pmode}' requires observer_character_slug")
        if obs and obs in tgts:
            errs.append(f"camera_perspective: observer '{obs}' cannot also be in target_character_slugs")
        min_targets = 3 if pmode.endswith("_3") else (2 if pmode.endswith("_2") else 1)
        if len(tgts) < min_targets:
            errs.append(f"camera_perspective.mode '{pmode}' requires at least {min_targets} target_character_slugs (got {len(tgts)})")

    # Reference file checks
    slug = motion_slug(m)
    search_dirs = [STUDIO_ROOT, base_dir, os.path.join(MOTION_ROOT, slug), os.path.join(MOTION_ROOT, slug, "pics")]
    for ref in manifest(m, char_info):
        fpath = ref["file"]
        found = os.path.exists(fpath) if os.path.isabs(fpath) else any(os.path.exists(os.path.join(d, fpath)) for d in search_dirs)
        if not found:
            msg = f"reference file for slot '{ref['slot']}' not found: {fpath}"
            if strict_refs:
                errs.append(msg)
            else:
                warnings.append(msg)

    return errs, warnings, char_info


def env_physics_text(m):
    parts = []
    w = g(m, "environmental_interaction.wind")
    if g(w, "enabled") is True and g(w, "strength", "none") != "none":
        parts.append(
            f"PS2 wind physics ({human(g(w, 'strength'))} blowing {g(w, 'direction')}): "
            f"{g(w, 'hair_ps2_translation')}; {g(w, 'cloth_ps2_translation')}"
        )
    wt = g(m, "environmental_interaction.water_and_wetness")
    if g(wt, "enabled") is True and g(wt, "event", "none") != "none":
        parts.append(
            f"PS2 water/wetness physics ({human(g(wt, 'event'))}): "
            f"{g(wt, 'splash_ps2_translation')}; {g(wt, 'wet_cloth_ps2_translation')}; {g(wt, 'wet_skin_ps2_translation')}"
        )
    du = g(m, "environmental_interaction.dust_and_impacts")
    if g(du, "enabled") is True and g(du, "effect"):
        parts.append(f"PS2 dust/impact ({g(du, 'effect')}): {g(du, 'ps2_translation')}")
    return "; ".join(parts)


def sections(m, char_info):
    s = {}
    tier = g(m, "meta.motion_tier", "upgraded_ps2_plus")
    era_label = ERA.get(g(m, "meta.era_variant"), human(g(m, "meta.era_variant")))

    s["tier_core"] = (
        f"PS2-era 3D game character motion ({era_label}), {MOTION_TIER_RULES[tier]}, "
        f"{g(m, 'ps2_motion_rules.rig_bones_feel')}, {g(m, 'ps2_motion_rules.hands_grammar')}, "
        f"{g(m, 'ps2_motion_rules.foot_grounding')}, {g(m, 'ps2_motion_rules.transitions')}"
    )
    s["char"] = (
        f"target character (match attached [character_sheet] reference): {char_info['summary']}"
        if char_info.get("sheet")
        else (f"target character: {char_info['summary']}" if char_info.get("summary") else "")
    )
    s["lock"] = "; ".join(g(m, "consistency.motion_lock_tokens", []))

    ref = g(m, "pose_and_reaction_reference")
    mode = g(ref, "mode")
    if mode in ("pose_image", "reaction_video"):
        slot = "reaction_vid_1" if mode == "reaction_video" else "pose_1"
        anchors = g(ref, "motion_anchors", {})
        atxt = "; ".join(f"{human(k)}: {v}" for k, v in anchors.items() if v)
        s["pose_ref"] = (
            f"pose and reaction taken from attached [{slot}] at strength {g(ref, 'strength')} "
            f"({g(ref, 'transfer_rule')})"
            + (f", anchors: {atxt}" if atxt else "")
        )
    else:
        s["pose_ref"] = ""

    preset = g(m, "body_and_gestures.gesture_preset", "custom")
    preset_txt = GESTURE_PRESETS.get(preset, "")
    s["body"] = j(
        f"start stance: {g(m, 'body_and_gestures.starting_stance')}",
        f"gesture grammar: {preset_txt}" if preset_txt else "",
        f"action: {g(m, 'body_and_gestures.primary_action')}",
        f"secondary gesture: {g(m, 'body_and_gestures.secondary_gesture')}" if g(m, "body_and_gestures.secondary_gesture") else "",
        f"end stance: {g(m, 'body_and_gestures.ending_stance')}",
    )
    s["face"] = j(
        f"expression arc: {g(m, 'facial_and_lipsync.expression_arc')}",
        g(m, "facial_and_lipsync.brow_and_eye_acting"),
        g(m, "facial_and_lipsync.lipsync_style"),
        g(m, "facial_and_lipsync.blink_style"),
    )
    s["env_fx"] = env_physics_text(m)

    beats = [b for b in g(m, "timeline_beats", []) if b.get("action")]
    s["beats"] = " ".join(
        f"[{b.get('time', '')}] {j(b.get('action'), b.get('expression'), b.get('env_trigger'))}."
        for b in beats
    )
    cp = g(m, "camera_perspective", {}) or {}
    pmode = cp.get("mode", "group_master")
    persp_txt = ""
    if pmode != "group_master":
        obs = cp.get("observer_character_slug", "")
        tgts = ", ".join(cp.get("target_character_slugs", []))
        side = cp.get("observer_screen_side", "left")
        sec = human(cp.get("background_sector", "bar_counter"))
        if pmode.startswith("ots_"):
            persp_txt = (
                f"over-the-shoulder perspective ({human(pmode)}): camera positioned directly behind {obs}'s back/shoulder "
                f"on the foreground {side} edge (slightly darkened and softly out of focus) looking across the table at {tgts} "
                f"against the {sec} background sector, preserving 180-degree eyeline continuity"
            )
        else:
            persp_txt = (
                f"first-person POV perspective ({human(pmode)}): camera seeing directly through {obs}'s eyes "
                f"across the table toward {tgts} against the {sec} background sector"
            )

    s["camera"] = j(
        f"single continuous {g(m, 'camera_and_timing.duration_sec')}s shot at {g(m, 'ps2_motion_rules.fps')} fps",
        f"{g(m, 'camera_and_timing.aspect_ratio')} frame",
        g(m, "camera_and_timing.shot_type"),
        persp_txt,
        g(m, "camera_and_timing.camera_motion"),
    )
    aud = g(m, "audio_and_dialogue")
    lines_list = [ln for ln in (g(aud, "spoken_lines", []) or []) if str(ln).strip()]
    spoken_txt = " / ".join(f"\"{ln}\"" for ln in lines_list) if lines_list else (f"\"{g(aud, 'spoken_line')}\"" if g(aud, "spoken_line") else "")
    s["audio"] = j(
        f"spoken dialogue ({g(aud, 'voice_direction')}): {spoken_txt}" if spoken_txt else "",
        ("SFX: " + ", ".join(g(aud, "sfx", []))) if g(aud, "sfx") else "",
        f"ambience: {g(aud, 'ambience')}" if g(aud, "ambience") else "",
    )
    return s


def build_micro(m, char_info, max_tokens=77):
    tier = "PS2+ upgraded motion" if g(m, "meta.motion_tier") == "upgraded_ps2_plus" else "rigid 2001 PS2 motion"
    candidates = [
        f"PS2 3D game character, {tier}, 30 fps no motion blur, low-poly, matte",
        g(m, "meta.name"),
        char_info.get("slug", ""),
        g(m, "body_and_gestures.primary_action"),
        "chunky PS2 wind/water fx" if env_physics_text(m) else "",
    ]
    kept = []
    for part in candidates:
        if not part:
            continue
        trial = j(*kept, part)
        if est_tokens(trial) <= max_tokens:
            kept.append(part)
        else:
            rem = int(max_tokens / 1.35) - len(j(*kept).split())
            if rem >= 3:
                kept.append(" ".join(part.split()[:rem]))
            break
    out = j(*kept)
    while est_tokens(out) > max_tokens and " " in out:
        out = out.rsplit(" ", 1)[0].rstrip(",; ")
    return out


def compile_motion(m, char_info, warnings=None):
    s = sections(m, char_info)
    micro = build_micro(m, char_info, max_tokens=77)
    short = j(
        f"PS2 3D game cutscene ({human(g(m, 'meta.motion_tier'))}), {g(m, 'camera_and_timing.duration_sec')}s, 30 fps no motion blur",
        s["char"], s["lock"], g(m, "body_and_gestures.primary_action"),
        s["env_fx"],
    )
    medium = j(s["tier_core"], s["char"], s["pose_ref"], s["lock"], s["body"], s["face"], s["env_fx"])
    long_video = j(s["camera"], s["tier_core"], s["char"], s["pose_ref"], s["lock"], s["body"], s["face"], s["env_fx"], s["beats"], s["audio"])
    keyframe = j(
        "PS2-era 3D game cutscene starting keyframe still image, 2003 low-poly faceted character, 256px/512px matte textures, blob shadow, 480i CRT",
        s["char"], s["pose_ref"],
        f"pose: {g(m, 'body_and_gestures.starting_stance')}",
        g(m, "camera_and_timing.shot_type"),
        f"{g(m, 'camera_and_timing.aspect_ratio')} frame",
    )

    all_prompts = {
        "micro": micro,
        "short": short,
        "medium": medium,
        "long_video_prompt": long_video,
        "keyframe_pose_prompt": keyframe,
    }
    wc = lambda t: len(t.split())
    return {
        "schema_version": g(m, "schema_version", "2.0"),
        "motion_id": g(m, "meta.motion_id"),
        "character_slug": char_info.get("slug", ""),
        "prompts": {
            "micro_77_token_safe": micro,
            "short": short,
            "medium": medium,
            "long_video_prompt": long_video,
            "keyframe_pose_prompt": keyframe,
        },
        "negative_prompt": ", ".join(g(m, "negative", [])),
        "reference_manifest": manifest(m, char_info),
        "timeline_beats": g(m, "timeline_beats", []),
        "warnings": warnings or [],
        "stats": {
            "words": {k: wc(v) for k, v in all_prompts.items()},
            "approx_tokens": {k: est_tokens(v) for k, v in all_prompts.items()},
            "micro_within_77_tokens": est_tokens(micro) <= 77,
        },
        "drift_checklist": g(m, "consistency.drift_checklist", []),
    }


def main():
    parser = argparse.ArgumentParser(description="Compile a PS2+ character motion JSON into tiered prompts.")
    parser.add_argument("motion_json", help="Path to motion JSON file")
    parser.add_argument("--strict-refs", action="store_true", help="Block if any reference file is missing")
    args = parser.parse_args()

    with open(args.motion_json) as f:
        motion = json.load(f)
    m = load_merged(motion)
    base_dir = os.path.dirname(os.path.abspath(args.motion_json))
    errs, warnings, char_info = validate(m, base_dir=base_dir, strict_refs=args.strict_refs)
    if errs:
        print("BLOCKED:")
        for e in errs:
            print(" -", e)
        sys.exit(2)

    out = compile_motion(m, char_info, warnings=warnings)
    fallback_stem = os.path.splitext(os.path.basename(args.motion_json))[0]
    slug = motion_slug(m, fallback_stem=fallback_stem)
    motion_dir = os.path.join(MOTION_ROOT, slug)
    pics_dir = os.path.join(motion_dir, "pics")
    os.makedirs(pics_dir, exist_ok=True)

    src_dest = os.path.join(motion_dir, f"{slug}.json")
    if os.path.abspath(args.motion_json) != os.path.abspath(src_dest):
        with open(src_dest, "w") as f:
            json.dump(motion, f, indent=2)

    path = os.path.join(motion_dir, f"{slug}.compiled.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2)

    readme_path = os.path.join(motion_dir, "README.md")
    if not os.path.exists(readme_path):
        name = g(m, "meta.name") or slug
        mid = g(m, "meta.motion_id")
        checklist = "\n".join(f"- [ ] {item}" for item in g(m, "consistency.drift_checklist", []))
        readme_md = (
            f"# {mid} — {name}\n\n"
            f"**Motion Tier:** `{g(m, 'meta.motion_tier')}` · **Duration:** {g(m, 'camera_and_timing.duration_sec')}s @ {g(m, 'ps2_motion_rules.fps')} fps  \n"
            f"**Linked Character:** `{char_info.get('slug') or 'custom'}`\n\n"
            f"## Files\n"
            f"- Source Spec: [{slug}.json]({slug}.json)\n"
            f"- Compiled Prompts: [{slug}.compiled.json]({slug}.compiled.json)\n"
            f"- Pose/Keyframe Pics: `pics/`\n\n"
            f"## Drift Checklist\n{checklist}\n"
        )
        with open(readme_path, "w") as f:
            f.write(readme_md)

    print(json.dumps(out, indent=2))
    if warnings:
        print("\nWARNINGS:")
        for w in warnings:
            print(" -", w)
    print("\nMotion folder:", motion_dir)
    print("Pics folder:  ", pics_dir)
    print("README:       ", readme_path)
    print("Written:      ", path)


if __name__ == "__main__":
    main()
