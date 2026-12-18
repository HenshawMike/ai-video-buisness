#!/usr/bin/env python3
"""
PS2 Keyframe Engine Compiler (the_keyframe_engine)
--------------------------------------------------
Deterministic compiler and continuity gatekeeper for AI-rendered 3D PS2 Scene Keyframes.
Eliminates the 8 real-world failure modes of AI storyboard generation:
  1. 3D Floor-Plan Spatial Lock (computes screen-left / screen-right from compass_facing)
  2. 30-Degree Film Cut Rule (blocks accidental jump-cut repeats on adjacent shots)
  3. 3-Reference-Image Cap Solver (auto-generates 2-pass surgical identity-lock plans when >3 refs)
  4. Wall-Flush & PS2 Furniture Lock (prevents phantom tables & missing booth backrests)
  5. Retro PS2 Fidelity Ceiling (blocks modern HD/glossy cafe drift)
  6. Clean Cinematic Frame Rule (ZERO health bars, ZERO minimaps, ZERO game HUD)
  7. Anti-Cutout 3D Scene Rule (forbids 2D sprite collages as video starting frames)
  8. Commercial/Brand Safety (blank logos/signage, fictional subjects)

Usage:
  python3 ps2_keyframe_compile.py <keyframe_pack.json>
  python3 ps2_keyframe_compile.py --self-test
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


FORBIDDEN_HUD_TOKENS = [
    "health bar",
    "health_bar",
    "minimap",
    "mini-map",
    "ammo counter",
    "game hud",
    "[x] continue",
    "xp bar",
    "quest marker",
]

ALLOWED_RIGS = {
    "wide_master",
    "tight_eye_level_ots",
    "reverse_closeup",
    "two_shot_tight",
    "reverse_ots_group",
    "bookend_pullback",
}

ALLOWED_ELEVATIONS = {
    "high_aisle",
    "seated_eye_level",
    "subtle_low_angle",
}

# Maps camera_facing -> (screen_left_compass, screen_right_compass, background_compass)
COMPASS_PROJECTION: Dict[str, Tuple[str, str, str]] = {
    "east": ("north", "south", "east"),
    "west": ("south", "north", "west"),
    "north": ("west", "east", "north"),
    "south": ("east", "west", "south"),
    "north_east": ("north", "south", "east"),
    "north_west": ("west", "north", "west"),
}


class KeyframeGateError(ValueError):
    """Raised when a keyframe pack violates one or more hard continuity/safety gates."""


def _check_hud_clean(spec: Dict[str, Any], errors: List[str]) -> None:
    era = spec.get("era_profile", {})
    if era.get("ui_overlay"):
        errors.append("GATE 6 (Clean Frame): era_profile.ui_overlay MUST be empty [] (no health bars/HUD).")
    if era.get("clean_cinema_frame") is not True:
        errors.append("GATE 6 (Clean Frame): era_profile.clean_cinema_frame MUST be true.")

    # Scan shot action poses & video prompts for forbidden HUD phrasing (positive requests)
    for shot in spec.get("shots", []):
        sid = shot.get("shot_id", "UNKNOWN")
        for field in ("t0_action_pose", "video_motion_prompt_higgsfield"):
            txt = (shot.get(field) or "").lower()
            for tok in FORBIDDEN_HUD_TOKENS:
                if tok in txt and f"no {tok}" not in txt and f"zero {tok}" not in txt:
                    errors.append(f"GATE 6 (Clean Frame) [{sid}.{field}]: Forbidden HUD token '{tok}' detected.")


def _compute_screen_order(
    camera_facing: str,
    visible_chars: List[str],
    seat_assignments: Dict[str, Dict[str, Any]],
    ots_fg: Optional[str],
) -> Dict[str, Any]:
    """Mathematically projects 3D booth seats onto 2D screen-left / screen-right."""
    left_dir, right_dir, bg_dir = COMPASS_PROJECTION[camera_facing]
    screen_left: List[str] = []
    screen_right: List[str] = []
    center_or_other: List[str] = []

    for cid in visible_chars:
        if cid == ots_fg:
            continue
        seat = seat_assignments[cid]
        pos = seat.get("seat_position", "")
        bench = seat.get("bench", "")
        if camera_facing == "west":
            # Looking west from east bench: west bench (Cole) is center-left, east bench window-side (Maya) is screen-right
            if bench == "west":
                screen_left.append(cid)
            elif bench == "east":
                screen_right.append(cid)
            else:
                center_or_other.append(cid)
        elif camera_facing == "east":
            if left_dir in pos:
                screen_left.append(cid)
            elif right_dir in pos:
                screen_right.append(cid)
            else:
                center_or_other.append(cid)
        else:
            # Wide north_east / north_west establishing views: west bench is left, east bench is right
            if bench == "west":
                screen_left.append(cid)
            elif bench == "east":
                screen_right.append(cid)
            else:
                center_or_other.append(cid)

    return {
        "camera_facing": camera_facing,
        "screen_left_direction": left_dir,
        "screen_right_direction": right_dir,
        "background_direction": bg_dir,
        "screen_left_characters": screen_left,
        "screen_right_characters": screen_right,
        "center_characters": center_or_other,
        "ots_foreground_character": ots_fg,
    }


def _build_reference_passes(
    shot: Dict[str, Any],
    env_plate: str,
    seat_assignments: Dict[str, Dict[str, Any]],
    max_refs: int,
    base_prompt: str,
) -> List[Dict[str, Any]]:
    """
    GATE 3: Strictly enforces <= max_refs (default 3) reference images per generation pass.
    If a shot needs environment + 3 characters (4 total refs), automatically splits into:
      Pass 1 (3 refs): [environment_plate, char_1_sheet, char_2_sheet]
      Pass 2 (2 refs): [<pass_1_output>, char_3_sheet] (surgical identity lock)
    """
    visible = shot.get("visible_characters", [])
    ots_fg = shot.get("ots_foreground_character")

    # Prioritize characters whose faces are visible toward camera (non-OTS first)
    face_chars = [c for c in visible if c != ots_fg]
    ordered_chars = face_chars + ([ots_fg] if ots_fg and ots_fg in visible else [])

    # Build deduplicated list of (char_key, sheet_path)
    char_sheets: List[Tuple[str, str]] = []
    for c in ordered_chars:
        sheet = seat_assignments[c].get("sheet")
        if sheet:
            char_sheets.append((c, sheet))

    # Pass 1 always anchors to the locked environment plate + up to (max_refs - 1) character sheets
    pass1_capacity = max_refs - 1
    pass1_chars = char_sheets[:pass1_capacity]
    overflow_chars = char_sheets[pass1_capacity:]

    passes: List[Dict[str, Any]] = []
    passes.append(
        {
            "pass_number": 1,
            "pass_type": "base_scene_keyframe",
            "image_paths": [env_plate] + [s for _, s in pass1_chars],
            "anchored_characters": [c for c, _ in pass1_chars],
            "prompt": base_prompt,
        }
    )

    # For any overflow characters (e.g. 3rd character in a 3-person wide shot), emit surgical 2-image pass
    for idx, (c_key, c_sheet) in enumerate(overflow_chars, start=2):
        c_info = seat_assignments[c_key]
        passes.append(
            {
                "pass_number": idx,
                "pass_type": "surgical_identity_lock",
                "image_paths": [f"<OUTPUT_OF_PASS_{idx - 1}>", c_sheet],
                "anchored_characters": [c_key],
                "prompt": (
                    f"Surgical 2-image identity lock on Pass {idx - 1}. "
                    f"Keep EVERYTHING else in Image 1 100% IDENTICAL (camera angle, booth, table, lighting, other characters, background traffic/NPCs). "
                    f"ONLY update {c_key.upper()} ({c_info['visual_anchor']}) so their face, skin tone, hair, hands, and outfit match Image 2 with 100% accuracy. "
                    f"Authentic mid-PS2 (2003-2004) low-poly aesthetic, clean unobstructed cinema frame."
                ),
            }
        )

    return passes


def compile_keyframe_pack(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Validates all 8 Keyframe Engine gates and compiles deterministic generation passes."""
    errors: List[str] = []

    # GATE 7: Anti-Cutout 3D Scene Rule
    if spec.get("keyframe_mode") != "ai_rendered_3d_scene":
        errors.append("GATE 7 (Anti-Cutout): keyframe_mode MUST be 'ai_rendered_3d_scene' (no 2D sprite collages).")

    # GATE 8: Commercial / Brand Safety
    safety = spec.get("brand_safety", {})
    if safety.get("logo_policy") != "blank" or safety.get("signage_policy") != "blank":
        errors.append("GATE 8 (Brand Safety): logo_policy and signage_policy MUST both be 'blank'.")

    # GATE 6: Clean Cinematic Frame Rule
    _check_hud_clean(spec, errors)

    # GATE 5: Retro PS2 Fidelity Ceiling
    era = spec.get("era_profile", {})
    if not era.get("render_fidelity") or not era.get("anti_hd_drift"):
        errors.append("GATE 5 (PS2 Fidelity Ceiling): era_profile.render_fidelity and anti_hd_drift are required.")

    # GATE 1 & 4: Spatial Map & Furniture Lock
    smap = spec.get("spatial_map", {})
    env_plate = smap.get("environment_plate", "")
    wall_features = smap.get("wall_features", {})
    furn = smap.get("furniture_lock", {})
    seats = smap.get("seat_assignments", {})

    if not env_plate:
        errors.append("GATE 1 (Spatial Lock): spatial_map.environment_plate is required.")
    if not furn.get("seating_spec") or not furn.get("wall_flush_side"):
        errors.append("GATE 4 (Furniture/Wall Lock): furniture_lock.seating_spec and wall_flush_side are required.")
    if furn.get("no_phantom_tables") is not True:
        errors.append("GATE 4 (Furniture/Wall Lock): furniture_lock.no_phantom_tables MUST be true.")

    shots = spec.get("shots", [])
    if not shots:
        errors.append("Pack must contain at least 1 shot.")

    max_refs = int(spec.get("max_refs_per_pass", 3))
    if max_refs > 3:
        errors.append("GATE 3 (Ref Cap): max_refs_per_pass cannot exceed 3 for Nano Banana compatibility.")

    compiled_shots: List[Dict[str, Any]] = []
    prev_rig_elev: Optional[Tuple[str, str, str]] = None

    for shot in shots:
        sid = shot.get("shot_id", "UNKNOWN")
        rig = shot.get("camera_rig", "")
        elev = shot.get("camera_elevation", "")
        facing = shot.get("camera_facing", "")
        visible = shot.get("visible_characters", [])
        ots_fg = shot.get("ots_foreground_character")

        if rig not in ALLOWED_RIGS:
            errors.append(f"GATE 2 [{sid}]: Invalid camera_rig '{rig}'. Allowed: {sorted(ALLOWED_RIGS)}")
        if elev not in ALLOWED_ELEVATIONS:
            errors.append(f"GATE 2 [{sid}]: Invalid camera_elevation '{elev}'. Allowed: {sorted(ALLOWED_ELEVATIONS)}")
        if facing not in COMPASS_PROJECTION:
            errors.append(f"GATE 1 [{sid}]: Invalid camera_facing '{facing}'. Allowed: {sorted(COMPASS_PROJECTION)}")

        # GATE 2: 30-Degree Film Cut Rule (no adjacent identical rig+elevation+facing)
        cur_sig = (rig, elev, facing)
        if prev_rig_elev == cur_sig and not shot.get("allow_continuous_angle", False):
            errors.append(
                f"GATE 2 (30-Degree Rule) [{sid}]: Adjacent shot repeats exact (rig={rig}, elevation={elev}, facing={facing}) — causes a jump cut!"
            )
        prev_rig_elev = cur_sig

        # GATE 1: Validate all visible characters exist in seat_assignments
        for c in visible:
            if c not in seats:
                errors.append(f"GATE 1 (Spatial Lock) [{sid}]: Character '{c}' missing from spatial_map.seat_assignments.")

        # GATE 1: No vanishing benchmate in reverse_ots_group
        if rig == "reverse_ots_group":
            east_bench_chars = [k for k, v in seats.items() if v.get("bench") == "east"]
            missing_mates = [c for c in east_bench_chars if c not in visible]
            if missing_mates:
                errors.append(
                    f"GATE 1 (No Vanishing Benchmate) [{sid}]: reverse_ots_group MUST include all benchmates; missing: {missing_mates}"
                )

        # GATE 2: Tight eye-level OTS must fill >= 55% frame so it isn't a pasted wide jump-cut
        if rig == "tight_eye_level_ots" and int(shot.get("subject_frame_fill_pct", 0)) < 55:
            errors.append(
                f"GATE 2 (True OTS Rule) [{sid}]: tight_eye_level_ots requires subject_frame_fill_pct >= 55 to prevent wide-floor jump cuts."
            )

        if errors:
            continue

        proj = _compute_screen_order(facing, visible, seats, ots_fg)
        bg_wall_desc = wall_features.get(proj["background_direction"], "")
        left_wall_desc = wall_features.get(proj["screen_left_direction"], "")
        right_wall_desc = wall_features.get(proj["screen_right_direction"], "")

        # Compose deterministic, zero-drift Nano Banana prompt
        char_lines = []
        for c in visible:
            c_seat = seats[c]
            side_tag = (
                "FOREGROUND OTS EDGE"
                if c == ots_fg
                else (
                    "SCREEN-LEFT"
                    if c in proj["screen_left_characters"]
                    else ("SCREEN-RIGHT" if c in proj["screen_right_characters"] else "CENTER")
                )
            )
            char_lines.append(
                f"- {c.upper()} ({side_tag}, {c_seat['bench']} bench / {c_seat['seat_position']}, faces {c_seat['faces']}): {c_seat['visual_anchor']}."
            )

        anti_jump_clause = (
            "TRUE TIGHT EYE-LEVEL 50mm OTS MEDIUM SHOT: Subjects fill 60-70% of frame chest-up; DO NOT show wide aisle floor or ceiling tiles."
            if rig == "tight_eye_level_ots"
            else f"Camera rig: {rig} ({shot.get('lens_mm', 35)}mm lens, {elev} elevation, facing {facing})."
        )

        wall_flush = furn["wall_flush_side"]
        base_prompt = (
            f"Generate a {spec.get('aspect_ratio', '16:9')} mid-PS2 (2003-2004) 3D cinematic keyframe for {sid} ({shot.get('title', '')}).\n\n"
            f"CAMERA & 3D SPATIAL LOCK:\n"
            f"- {anti_jump_clause}\n"
            f"- Screen-LEFT side corresponds to {proj['screen_left_direction'].upper()} ({left_wall_desc}).\n"
            f"- Screen-RIGHT side corresponds to {proj['screen_right_direction'].upper()} ({right_wall_desc}).\n"
            f"- Background directly behind subjects ({proj['background_direction'].upper()}): {bg_wall_desc}.\n\n"
            f"LOCKED CHARACTER POSITIONS (DO NOT FLIP OR OMIT ANYONE):\n"
            + "\n".join(char_lines)
            + f"\n\nACTION POSE (t=0.0s):\n- {shot.get('t0_action_pose', '')}\n"
            f"- Window/Traffic Cue: {shot.get('window_traffic_cue', 'none')}\n"
            f"- Background NPC Cue: {shot.get('background_npc_cue', 'none')}\n\n"
            f"FURNITURE & WALL-FLUSH LOCK:\n"
            f"- Table ({furn.get('table_spec', '')}) sits FLUSH against the {wall_flush.upper()} wall (ZERO gap, ZERO extra phantom tables).\n"
            f"- Booth Seating: {furn.get('seating_spec', '')} visible continuously behind seated characters.\n\n"
            f"PS2 STYLE & HARD CONSTRAINTS:\n"
            f"- {era['render_fidelity']}.\n"
            f"- {era['anti_hd_drift']}.\n"
            f"- Clean unobstructed 16:9 cinema frame: ZERO health bars, ZERO minimaps, ZERO game HUD, ZERO readable text or brand logos."
        )

        passes = _build_reference_passes(shot, env_plate, seats, max_refs, base_prompt)

        compiled_shots.append(
            {
                "shot_id": sid,
                "title": shot.get("title", ""),
                "output_filename": shot.get("output_filename", f"{sid.lower()}.jpg"),
                "spatial_projection": proj,
                "pass_count": len(passes),
                "generation_passes": passes,
                "higgsfield_video_prompt": shot.get("video_motion_prompt_higgsfield", ""),
            }
        )

    if errors:
        raise KeyframeGateError("\n".join(f"  - {e}" for e in errors))

    return {
        "schema_version": "1.0",
        "compiled_by": "ps2_keyframe_compile.py",
        "pack_id": spec.get("pack_id"),
        "series_name": spec.get("series_name"),
        "episode_id": spec.get("episode_id"),
        "gates_passed": [
            "GATE_1_3D_SPATIAL_LOCK",
            "GATE_2_30_DEGREE_CUT_RULE",
            "GATE_3_MAX_3_REFS_AUTO_PASS_PLANNER",
            "GATE_4_WALL_FLUSH_AND_PS2_FURNITURE_LOCK",
            "GATE_5_PS2_FIDELITY_CEILING",
            "GATE_6_CLEAN_CINEMA_FRAME_NO_HUD",
            "GATE_7_ANTI_CUTOUT_3D_SCENE",
            "GATE_8_COMMERCIAL_BRAND_SAFETY",
        ],
        "shot_count": len(compiled_shots),
        "compiled_shots": compiled_shots,
    }


def _run_self_test() -> int:
    template_path = Path(__file__).parent / "ps2_keyframe_template.json"
    base = json.loads(template_path.read_text(encoding="utf-8"))

    passed = 0
    total = 6

    # Test 1: Valid 3-character wide shot auto-splits into 2 passes (3 refs + 2 refs)
    out = compile_keyframe_pack(base)
    s0 = out["compiled_shots"][0]
    assert s0["pass_count"] == 2, f"Expected 2 passes for 3 chars + 1 env, got {s0['pass_count']}"
    assert len(s0["generation_passes"][0]["image_paths"]) == 3
    assert len(s0["generation_passes"][1]["image_paths"]) == 2
    passed += 1

    # Test 2: Spatial projection facing EAST puts Maya on screen-left, Leo on screen-right
    east_spec = json.loads(json.dumps(base))
    east_spec["shots"][0].update(
        {
            "camera_rig": "tight_eye_level_ots",
            "camera_elevation": "seated_eye_level",
            "camera_facing": "east",
            "subject_frame_fill_pct": 65,
            "visible_characters": ["cole", "maya", "leo"],
            "ots_foreground_character": "cole",
        }
    )
    out_east = compile_keyframe_pack(east_spec)
    proj = out_east["compiled_shots"][0]["spatial_projection"]
    assert proj["screen_left_characters"] == ["maya"], f"Expected Maya on screen-left, got {proj}"
    assert proj["screen_right_characters"] == ["leo"], f"Expected Leo on screen-right, got {proj}"
    passed += 1

    # Test 3: GATE 6 catches health bar HUD
    bad_hud = json.loads(json.dumps(base))
    bad_hud["era_profile"]["ui_overlay"] = ["health_bar"]
    try:
        compile_keyframe_pack(bad_hud)
        raise AssertionError("Expected GATE 6 failure")
    except KeyframeGateError as exc:
        assert "GATE 6" in str(exc)
        passed += 1

    # Test 4: GATE 2 catches adjacent jump-cut repeat
    bad_jump = json.loads(json.dumps(base))
    bad_jump["shots"].append(json.loads(json.dumps(base["shots"][0])))
    bad_jump["shots"][1]["shot_id"] = "S1E01_SH02"
    try:
        compile_keyframe_pack(bad_jump)
        raise AssertionError("Expected GATE 2 jump-cut failure")
    except KeyframeGateError as exc:
        assert "GATE 2" in str(exc)
        passed += 1

    # Test 5: GATE 1 catches vanishing benchmate in reverse_ots_group
    bad_vanish = json.loads(json.dumps(base))
    bad_vanish["shots"][0].update(
        {
            "camera_rig": "reverse_ots_group",
            "camera_elevation": "seated_eye_level",
            "camera_facing": "west",
            "visible_characters": ["cole", "maya"],
            "ots_foreground_character": "maya",
        }
    )
    try:
        compile_keyframe_pack(bad_vanish)
        raise AssertionError("Expected GATE 1 vanishing benchmate failure")
    except KeyframeGateError as exc:
        assert "No Vanishing Benchmate" in str(exc)
        passed += 1

    # Test 6: GATE 7 catches 2D sprite cutout mode
    bad_sprite = json.loads(json.dumps(base))
    bad_sprite["keyframe_mode"] = "2d_sprite_collage"
    try:
        compile_keyframe_pack(bad_sprite)
        raise AssertionError("Expected GATE 7 anti-cutout failure")
    except KeyframeGateError as exc:
        assert "GATE 7" in str(exc)
        passed += 1

    print(f"[PASS] Keyframe Engine self-test: {passed}/{total} continuity & safety gates verified!")
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 ps2_keyframe_compile.py <pack.json> | --self-test")
        return 1

    if sys.argv[1] == "--self-test":
        return _run_self_test()

    in_path = Path(sys.argv[1]).resolve()
    spec = json.loads(in_path.read_text(encoding="utf-8"))
    try:
        compiled = compile_keyframe_pack(spec)
    except KeyframeGateError as exc:
        print(f"[BLOCKED] Keyframe Engine continuity gates failed:\n{exc}", file=sys.stderr)
        return 2

    out_path = in_path.with_suffix(".compiled.json")
    out_path.write_text(json.dumps(compiled, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Compiled {compiled['shot_count']} shots -> {out_path}")
    for s in compiled["compiled_shots"]:
        print(
            f"  - {s['shot_id']} ({s['output_filename']}): "
            f"{s['pass_count']} pass(es), "
            f"L={s['spatial_projection']['screen_left_characters']} "
            f"R={s['spatial_projection']['screen_right_characters']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
