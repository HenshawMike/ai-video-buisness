#!/usr/bin/env python3
"""PS2 character prompt compiler (v2.0).

Usage:
  python ps2_compile.py character.json [--strict-refs]

Merges your character file over ps2_character_template.json, validates it
(including schema enums, hex colours, and rights/consent gates), then compiles
the JSON into:
  - micro_77_token_safe (hard-capped <= 77 est. tokens)
  - short / medium / long story-frame prompts
  - character_sheet (clean multi-view turnaround sheet, no scene/UI)
  - video_motion (long + animation & lipsync block)
  - negative_prompt, reference_manifest, warnings, stats, drift_checklist
"""
import argparse
import copy
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TCE_ROOT = os.path.dirname(HERE)

SUBJECT_TYPES = {"fictional", "self", "consenting_adult_real", "licensed"}
REAL = {"self", "consenting_adult_real", "licensed"}
LOGO_POLICIES = {"blank", "generic_invented", "original_owned", "reference_personal_use_only"}
LIKENESS_MODES = {"none_original_design", "reference_image"}
UNDERTONES = {"warm", "cool", "neutral", "olive", "red"}
ERA = {
    "early_2000_2002": "early PS2 (2000-2002)",
    "mid_2003_2004": "mid PS2 (2003-2004)",
    "late_2005_2006": "late PS2 (2005-2006)",
}
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


# ---------- helpers ----------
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


def character_slug(c, fallback_stem="character"):
    raw = g(c, "meta.name") or g(c, "meta.character_id") or fallback_stem
    slug = re.sub(r"[^a-z0-9]+", "_", str(raw).strip().lower()).strip("_")
    return slug or fallback_stem


def load_merged(char):
    with open(os.path.join(HERE, "ps2_character_template.json")) as f:
        tmpl = strip_hints(json.load(f))
    return merge(tmpl, strip_hints(char))


# ---------- validation and rights gates ----------
def _check_hex(errs, label, val):
    if val not in ("", None) and not HEX_RE.match(str(val)):
        errs.append(f"invalid hex colour for {label}: '{val}' (expected #RRGGBB)")


def validate(c, base_dir=HERE, strict_refs=False):
    errs = []
    warnings = []

    required = [
        "meta.character_id",
        "skin.monk_scale",
        "skin.undertone",
        "skin.tone_description",
        "skin.hex_base",
        "skin.hex_shadow",
        "skin.hex_highlight",
        "hair.color_hex",
        "hair.style",
        "palette.primary",
    ]
    for p in required:
        if g(c, p) in ("", None):
            errs.append(f"missing required field: {p}")

    # Enum & range checks
    era = g(c, "meta.era_variant")
    if era and era not in ERA:
        errs.append(f"invalid meta.era_variant: '{era}' (expected one of {', '.join(sorted(ERA))})")

    st = g(c, "safety_and_rights.subject_type")
    if st not in SUBJECT_TYPES:
        errs.append(f"invalid safety_and_rights.subject_type: '{st}' (expected one of {', '.join(sorted(SUBJECT_TYPES))})")

    pol = g(c, "safety_and_rights.logo_policy")
    if pol not in LOGO_POLICIES:
        errs.append(f"invalid safety_and_rights.logo_policy: '{pol}' (expected one of {', '.join(sorted(LOGO_POLICIES))})")

    mode = g(c, "face.likeness.mode")
    if mode not in LIKENESS_MODES:
        errs.append(f"invalid face.likeness.mode: '{mode}' (expected one of {', '.join(sorted(LIKENESS_MODES))})")

    monk = g(c, "skin.monk_scale", None)
    if monk is not None and (isinstance(monk, bool) or not isinstance(monk, int) or not (1 <= monk <= 10)):
        errs.append(f"skin.monk_scale must be an integer between 1 and 10 (got {monk!r})")

    undertone = g(c, "skin.undertone")
    if undertone and undertone not in UNDERTONES:
        errs.append(f"invalid skin.undertone: '{undertone}' (expected one of {', '.join(sorted(UNDERTONES))})")

    strength = g(c, "face.likeness.strength", None)
    if strength is not None and (isinstance(strength, bool) or not isinstance(strength, (int, float)) or not (0.0 <= float(strength) <= 1.0)):
        errs.append(f"face.likeness.strength must be a number between 0.0 and 1.0 (got {strength!r})")

    # Hex colour validation
    for field in [
        "skin.hex_base", "skin.hex_shadow", "skin.hex_highlight",
        "hair.color_hex", "face.brows.color_hex", "face.eyes.color_hex",
        "palette.primary", "palette.secondary", "palette.accent", "palette.outline",
        "footwear.color_hex",
    ]:
        _check_hex(errs, field, g(c, field))
    for i, L in enumerate(g(c, "clothing.layers", [])):
        _check_hex(errs, f"clothing.layers[{i}].color_hex", L.get("color_hex"))
    for i, a in enumerate(g(c, "accessories", [])):
        _check_hex(errs, f"accessories[{i}].color_hex", a.get("color_hex"))

    # Safety & rights gates
    commercial = g(c, "safety_and_rights.commercial_use") is True

    if g(c, "safety_and_rights.is_adult") is not True:
        errs.append("characters must be adults (is_adult must be true)")
    if g(c, "safety_and_rights.public_figure") is True:
        errs.append("public figures are blocked: likeness of celebrities or politicians is not allowed")
    if st in REAL and g(c, "safety_and_rights.consent_confirmed") is not True:
        errs.append("real-person likeness needs consent_confirmed = true")
    if mode == "reference_image":
        if st not in REAL:
            errs.append("face.likeness.mode = reference_image requires a real-person subject_type (self, consenting_adult_real, licensed)")
        if not g(c, "face.likeness.reference_images", []):
            errs.append("reference_image mode needs at least one file in face.likeness.reference_images")
    if commercial and pol == "reference_personal_use_only":
        errs.append("logo_policy reference_personal_use_only cannot be combined with commercial_use")

    # Per-item logo_policy_override checks (clothing, footwear, accessories)
    for L in g(c, "clothing.layers", []):
        ov = L.get("logo_policy_override")
        if ov:
            if ov not in LOGO_POLICIES:
                errs.append(f"clothing layer '{L.get('slot')}': invalid logo_policy_override '{ov}'")
            elif ov == "reference_personal_use_only" and commercial:
                errs.append(f"clothing layer '{L.get('slot')}': personal-use logos cannot be used commercially")

    fw_ov = g(c, "footwear.logo_policy_override")
    if fw_ov:
        if fw_ov not in LOGO_POLICIES:
            errs.append(f"footwear: invalid logo_policy_override '{fw_ov}'")
        elif fw_ov == "reference_personal_use_only" and commercial:
            errs.append("footwear: personal-use logos cannot be used commercially")

    for a in g(c, "accessories", []):
        ov = a.get("logo_policy_override")
        if ov:
            if ov not in LOGO_POLICIES:
                errs.append(f"accessory '{a.get('item')}': invalid logo_policy_override '{ov}'")
            elif ov == "reference_personal_use_only" and commercial:
                errs.append(f"accessory '{a.get('item')}': personal-use logos cannot be used commercially")

    # Reference file existence check (checks input dir, character dir, and character/pics/)
    slug = character_slug(c)
    search_dirs = [base_dir, os.path.join(TCE_ROOT, slug), os.path.join(TCE_ROOT, slug, "pics")]
    for ref in manifest(c):
        fpath = ref["file"]
        if os.path.isabs(fpath):
            found = os.path.exists(fpath)
        else:
            found = any(os.path.exists(os.path.join(d, fpath)) for d in search_dirs)
        if not found:
            msg = f"reference image for slot '{ref['slot']}' not found: {fpath}"
            if strict_refs:
                errs.append(msg)
            else:
                warnings.append(msg)

    return errs, warnings


# ---------- reference manifest & prompt bindings ----------
def manifest(c):
    m = []
    for i, p in enumerate(g(c, "face.likeness.reference_images", []), 1):
        m.append({"slot": f"face_{i}", "role": "face identity cues only", "file": p})
    for L in g(c, "clothing.layers", []):
        if L.get("reference_image"):
            m.append({
                "slot": L.get("slot") or "clothing",
                "role": f"garment shape, colour and pattern ({L.get('garment', 'garment')})",
                "file": L["reference_image"],
            })
    if g(c, "footwear.reference_image"):
        m.append({
            "slot": "footwear",
            "role": f"shoe shape and colour ({g(c, 'footwear.type') or 'footwear'})",
            "file": g(c, "footwear.reference_image"),
        })
    for a in g(c, "accessories", []):
        if a.get("reference_image"):
            m.append({
                "slot": a.get("item", "accessory"),
                "role": "accessory shape and colour",
                "file": a["reference_image"],
            })
    return m


def item_ref_instructions(c):
    """Build explicit prompt instructions for non-face reference images."""
    lines = []
    for L in g(c, "clothing.layers", []):
        if L.get("reference_image"):
            slot = L.get("slot") or "clothing"
            garment = L.get("garment") or slot
            trans = human(L.get("ps2_translation", "painted_on_texture"))
            lines.append(
                f"match [{slot}] reference image for {garment} shape, colour and pattern, translated to PS2 {trans}"
            )
    if g(c, "footwear.reference_image"):
        fw = g(c, "footwear.type") or "footwear"
        lines.append(f"match [footwear] reference image for {fw} silhouette and colour, simplified into PS2 wedge geometry")
    for a in g(c, "accessories", []):
        if a.get("reference_image"):
            item = a.get("item", "accessory")
            trans = human(a.get("ps2_translation", "flat_card"))
            lines.append(f"match [{item}] reference image for {item} shape and colour, simplified as PS2 {trans}")
    return "; ".join(lines)


def short_ref_hint(c):
    m = manifest(c)
    if not m:
        return ""
    slots = ", ".join(r["slot"] for r in m)
    return f"use attached refs ({slots}) stylized as PS2 low-poly"


# ---------- compile sections ----------
def sections(c):
    s = {}
    t = g(c, "ps2_technical.triangle_budget")
    face_px = g(c, "ps2_technical.texture.face_px")
    body_px = g(c, "ps2_technical.texture.body_px")
    cel = g(c, "ps2_technical.shading.cel_outline") is True
    genre = g(c, "meta.genre_flavor")
    era_label = ERA.get(g(c, "meta.era_variant"), human(g(c, "meta.era_variant")))

    s["style_short"] = (
        f"PS2-era 3D {genre} game character, about {t} triangles, low-poly, {body_px}px blurry textures, "
        "baked shadows, vertex-lit, waxy matte skin, blob shadow, aliased edges, 480i CRT"
        + (", cel-shaded thick outline" if cel else "")
    )
    s["style_core"] = (
        f"PS2-era 3D {genre} game character render, {era_label} look, low-poly model of about {t} triangles, "
        f"angular facets {g(c, 'ps2_technical.geometry.facets')}, "
        f"seams {g(c, 'ps2_technical.geometry.seams')}, "
        f"{human(g(c, 'ps2_technical.geometry.hands'))} hands, "
        f"{human(g(c, 'ps2_technical.geometry.feet'))} feet, "
        f"{face_px}px face and {body_px}px body low-resolution textures with "
        f"{g(c, 'ps2_technical.texture.filtering')} blur and colour banding, painted-on clothing folds and baked shadows, "
        f"{human(g(c, 'ps2_technical.shading.lighting'))} lighting, no global illumination, no PBR, "
        f"{g(c, 'skin.finish')} skin, {g(c, 'ps2_technical.shadow')} shadow under the feet, jagged aliased edges, soft 480i CRT feel"
        + (", cel-shaded with thick inverted-hull outline" if cel else "")
    )
    s["style_extra"] = (
        f"{g(c, 'ps2_technical.shading.light_count')} lights only, {human(g(c, 'ps2_technical.shading.specular'))}, "
        f"{g(c, 'ps2_technical.output.fog')}, {g(c, 'ps2_technical.rig.bones')}-bone rig, "
        f"{human(g(c, 'ps2_technical.rig.twist_artifact'))}, "
        f"artifacts: {', '.join(g(c, 'ps2_technical.artifacts', []))}"
    )

    s["identity"] = j(
        f"{g(c, 'identity.age_range')} adult {g(c, 'identity.sex_presentation')}".strip(),
        f"{g(c, 'identity.height_cm')} cm",
        f"{g(c, 'identity.build')} build",
        f"head-to-body ratio {g(c, 'body.head_to_body_ratio')}",
        g(c, "identity.posture"),
    )

    body_bits = [
        f"{g(c, 'body.shoulder_width')} shoulders" if g(c, "body.shoulder_width") else "",
        f"{g(c, 'body.torso')} torso" if g(c, "body.torso") else "",
        f"{g(c, 'body.arms')} arms" if g(c, "body.arms") else "",
        f"{g(c, 'body.legs')} legs" if g(c, "body.legs") else "",
        f"{g(c, 'body.hands_size')} hands" if g(c, "body.hands_size") else "",
        f"{g(c, 'body.feet_size')} feet" if g(c, "body.feet_size") else "",
        f"{g(c, 'body.neck')} neck" if g(c, "body.neck") else "",
    ]
    s["body"] = j(*body_bits)
    s["lock"] = "; ".join(g(c, "consistency.identity_lock_tokens", []))

    tone_desc = g(c, "skin.tone_description")
    s["skin_short"] = j(
        tone_desc,
        f"Monk {g(c, 'skin.monk_scale')} {g(c, 'skin.undertone')} undertone {g(c, 'skin.hex_base')}",
    )
    comp = (
        g(c, "skin.lighting_compensation")
        .replace("hex_base", g(c, "skin.hex_base"))
        .replace("hex_highlight", g(c, "skin.hex_highlight"))
    )
    s["skin"] = (
        f"{tone_desc}, skin tone Monk {g(c, 'skin.monk_scale')} "
        f"(Fitzpatrick {g(c, 'skin.fitzpatrick')}, {g(c, 'skin.undertone')} undertone), "
        f"base {g(c, 'skin.hex_base')}, shadow {g(c, 'skin.hex_shadow')}, highlight {g(c, 'skin.hex_highlight')}, "
        f"{g(c, 'skin.finish')}, {comp}"
        + (f", marks: {', '.join(g(c, 'skin.marks', []))}" if g(c, "skin.marks") else "")
    )

    lk = g(c, "face.likeness")
    face_bits = [
        f"{g(c, 'face.shape')} face",
        f"{g(c, 'face.forehead')} forehead" if g(c, "face.forehead") else "",
        f"{g(c, 'face.brows.thickness')} {g(c, 'face.brows.shape')} brows {g(c, 'face.brows.color_hex')}".strip(),
        f"{g(c, 'face.eyes.size')} {human(g(c, 'face.eyes.rendering'))} eyes {g(c, 'face.eyes.color_hex')}, looking {g(c, 'face.eye_direction')}, eye highlight: {g(c, 'face.eyes.highlight')}",
        f"{g(c, 'face.nose')} nose",
        f"{g(c, 'face.cheeks')} cheeks" if g(c, "face.cheeks") else "",
        f"{g(c, 'face.ears')} ears" if g(c, "face.ears") else "",
        f"{g(c, 'face.mouth.lips')} lips, {g(c, 'face.mouth.resting')}",
        g(c, "face.jaw_chin"),
        f"facial hair: {g(c, 'face.facial_hair')}",
        f"glasses: {g(c, 'face.glasses')}",
        f"expression: {g(c, 'face.expression_in_use')}",
        f"{g(c, 'face.blink')} blinking",
    ]
    if g(c, "face.marks"):
        face_bits.append("marks: " + ", ".join(g(c, "face.marks", [])))
    face = j(*face_bits)
    if g(lk, "mode") == "reference_image":
        anchors = g(lk, "anchors", {})
        anchor_txt = "; ".join(f"{human(k)}: {v}" for k, v in anchors.items() if v)
        face = (
            f"face likeness taken from attached [face_1] reference image(s) at strength {g(lk, 'strength')}, "
            f"simplified into a PS2 low-poly face texture while keeping these identity anchors: {anchor_txt}. "
            f"{g(lk, 'ps2_stylization_floor')}. Face details: {face}"
        )
    s["face"] = face

    s["hair_short"] = f"{g(c, 'hair.texture_type')} {g(c, 'hair.style')} hair {g(c, 'hair.color_hex')}"
    s["hair"] = (
        f"hair type {g(c, 'hair.texture_type')}, {g(c, 'hair.style')}, {g(c, 'hair.length')}, colour {g(c, 'hair.color_hex')}, "
        f"built as {human(g(c, 'hair.construction'))}, hairline {g(c, 'hair.hairline')}, {g(c, 'hair.edge_treatment')}, "
        f"physics: {g(c, 'hair.physics')}"
        + (f", accessories: {', '.join(g(c, 'hair.accessories', []))}" if g(c, "hair.accessories") else "")
    )

    layers = [L for L in g(c, "clothing.layers", []) if L.get("garment")]
    s["outfit_short"] = ", ".join(f"{L.get('color_hex', '')} {L['garment']}".strip() for L in layers[:3])
    s["outfit"] = "; ".join(
        j(
            f"{L.get('color_hex', '')} {L['garment']}".strip(),
            L.get("material_look"),
            L.get("pattern"),
            L.get("fit"),
            human(L.get("ps2_translation", "")),
            L.get("wear"),
        )
        for L in layers
    )
    s["shoes_short"] = j(g(c, "footwear.color_hex"), g(c, "footwear.type"), sep=" ")
    s["shoes"] = j(
        f"{g(c, 'footwear.color_hex')} {g(c, 'footwear.type')}".strip(),
        g(c, "footwear.sole"),
        g(c, "footwear.laces"),
        g(c, "footwear.wear"),
    )

    acc_parts = []
    for a in g(c, "accessories", []):
        placement = a.get("placement", "")
        trans = human(a.get("ps2_translation", ""))
        # Avoid repeating translation phrase if already stated in placement
        trans_part = "" if (trans and trans.lower() in placement.lower()) else trans
        acc_parts.append(j(a.get("item"), a.get("color_hex"), placement, trans_part, sep=" "))
    s["acc"] = "; ".join(p for p in acc_parts if p)

    s["item_refs"] = item_ref_instructions(c)
    s["ref_hint_short"] = short_ref_hint(c)

    s["palette"] = (
        f"limited palette: {g(c, 'palette.primary')}, {g(c, 'palette.secondary')}, {g(c, 'palette.accent')}, "
        f"outline {g(c, 'palette.outline')}, max {g(c, 'palette.max_colors')} colours, {g(c, 'palette.saturation')} saturation"
    )
    s["pose_short"] = f"{g(c, 'pose_and_camera.pose')}, {g(c, 'pose_and_camera.framing')}"
    s["pose"] = (
        f"{g(c, 'pose_and_camera.pose')}, {g(c, 'pose_and_camera.framing')}, {g(c, 'pose_and_camera.angle')}, "
        f"{g(c, 'pose_and_camera.camera')}, {g(c, 'pose_and_camera.lens')}"
    )

    views = ", ".join(human(v) for v in g(c, "render_target.views", ["front", "three_quarter", "side", "back"]))
    s["sheet_setup"] = j(
        g(c, "render_target.sheet_pose", "neutral A-pose turnaround character sheet"),
        f"views: {views}",
        g(c, "render_target.sheet_background", "flat neutral grey #808080 background, no scene, no UI"),
        "even neutral lighting, full body head to toe, orthographic game model sheet",
    )

    loc = g(c, "scene.location")
    tod = g(c, "scene.time_of_day")
    tod_part = "" if (tod and tod.lower() in loc.lower()) else tod
    s["scene"] = j(
        loc,
        tod_part,
        f"{g(c, 'scene.fog')} fog" if g(c, "scene.fog") else "",
        g(c, "scene.lighting_mood"),
        ("props: " + ", ".join(g(c, "scene.props", []))) if g(c, "scene.props") else "",
        ("UI: " + ", ".join(g(c, "scene.ui_overlay", []))) if g(c, "scene.ui_overlay") else "",
    )
    s["framing"] = f"{g(c, 'render_target.aspect_ratio')} canvas, {g(c, 'render_target.game_window')}"

    anim_bits = [
        f"{g(c, 'animation.fps')} fps",
        f"idle: {g(c, 'animation.idle')}" if g(c, "animation.idle") else "",
        f"walk: {g(c, 'animation.walk')}" if g(c, "animation.walk") else "",
        f"run: {g(c, 'animation.run')}" if g(c, "animation.run") else "",
        f"signature move: {g(c, 'animation.signature_move')}" if g(c, "animation.signature_move") else "",
        f"lipsync: {g(c, 'face.mouth.lipsync')}" if g(c, "face.mouth.lipsync") else "",
        g(c, "animation.secondary_motion"),
        g(c, "animation.loop_style"),
    ]
    s["anim"] = j(*anim_bits)
    return s


def build_micro(c, max_tokens=77):
    """Build a micro prompt guaranteed to stay within max_tokens."""
    lock_bits = g(c, "consistency.identity_lock_tokens", [])[:2]
    top = [L for L in g(c, "clothing.layers", []) if L.get("garment")][:1]
    candidates = [
        "PS2 game character, low-poly, blurry textures, baked shadows, waxy matte skin, aliased, CRT",
        f"{g(c, 'skin.tone_description')}, Monk {g(c, 'skin.monk_scale')} skin",
        f"{g(c, 'hair.style')} hair",
        top[0]["garment"] if top else "",
        "; ".join(lock_bits),
        short_ref_hint(c),
    ]
    kept = []
    for part in candidates:
        if not part:
            continue
        trial = j(*kept, part)
        if est_tokens(trial) <= max_tokens:
            kept.append(part)
        else:
            # Trim words from the overflowing part if space remains
            remaining_words = int(max_tokens / 1.35) - len(j(*kept).split())
            if remaining_words >= 3:
                kept.append(" ".join(part.split()[:remaining_words]))
            break
    out = j(*kept)
    # Final hard safety cap
    while est_tokens(out) > max_tokens and " " in out:
        out = out.rsplit(" ", 1)[0].rstrip(",; ")
    return out


def negatives(c):
    neg = list(g(c, "negative", []))
    pol = g(c, "safety_and_rights.logo_policy")
    if pol == "blank":
        neg += ["brand logos", "readable brand text"]
    return ", ".join(neg)


def compile_character(c, warnings=None):
    s = sections(c)
    micro = build_micro(c, max_tokens=77)
    short = j(
        s["style_short"], s["lock"], s["skin_short"], s["hair_short"],
        s["outfit_short"], s["shoes_short"], s["ref_hint_short"], s["pose_short"],
    )
    medium = j(
        s["style_core"], s["identity"], s["body"], s["lock"], s["skin"], s["face"],
        s["hair"], s["outfit"], s["shoes"], s["item_refs"], s["palette"], s["pose"],
    )
    long_ = j(
        s["style_core"], s["style_extra"], s["identity"], s["body"], s["lock"], s["skin"],
        s["face"], s["hair"], s["outfit"], s["shoes"], s["acc"], s["item_refs"],
        s["palette"], s["pose"], s["scene"], s["framing"],
    )
    sheet = j(
        s["sheet_setup"], s["style_core"], s["identity"], s["body"], s["lock"], s["skin"],
        s["face"], s["hair"], s["outfit"], s["shoes"], s["acc"], s["item_refs"], s["palette"],
    )
    video = j(long_, s["anim"])

    all_prompts = {
        "micro": micro,
        "short": short,
        "medium": medium,
        "long": long_,
        "character_sheet": sheet,
        "video_motion": video,
    }
    wc = lambda t: len(t.split())
    return {
        "schema_version": g(c, "schema_version", "2.0"),
        "character_id": g(c, "meta.character_id"),
        "prompts": {
            "micro_77_token_safe": micro,
            "short": short,
            "medium": medium,
            "long": long_,
            "character_sheet": sheet,
            "video_motion": video,
        },
        "negative_prompt": negatives(c),
        "reference_manifest": manifest(c),
        "warnings": warnings or [],
        "stats": {
            "words": {k: wc(v) for k, v in all_prompts.items()},
            "approx_tokens": {k: est_tokens(v) for k, v in all_prompts.items()},
            "micro_within_77_tokens": est_tokens(micro) <= 77,
        },
        "drift_checklist": g(c, "consistency.drift_checklist", []),
    }


def main():
    parser = argparse.ArgumentParser(description="Compile a PS2 character JSON into tiered prompts.")
    parser.add_argument("character_json", help="Path to character JSON file")
    parser.add_argument(
        "--strict-refs",
        action="store_true",
        help="Block compilation if any reference_image path does not exist on disk",
    )
    args = parser.parse_args()

    with open(args.character_json) as f:
        char = json.load(f)
    c = load_merged(char)
    base_dir = os.path.dirname(os.path.abspath(args.character_json))
    errs, warnings = validate(c, base_dir=base_dir, strict_refs=args.strict_refs)
    if errs:
        print("BLOCKED:")
        for e in errs:
            print(" -", e)
        sys.exit(2)

    out = compile_character(c, warnings=warnings)
    fallback_stem = os.path.splitext(os.path.basename(args.character_json))[0]
    slug = character_slug(c, fallback_stem=fallback_stem)
    char_dir = os.path.join(TCE_ROOT, slug)
    pics_dir = os.path.join(char_dir, "pics")
    os.makedirs(pics_dir, exist_ok=True)

    src_dest = os.path.join(char_dir, f"{slug}.json")
    if os.path.abspath(args.character_json) != os.path.abspath(src_dest):
        with open(src_dest, "w") as f:
            json.dump(char, f, indent=2)

    path = os.path.join(char_dir, f"{slug}.compiled.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2)

    readme_path = os.path.join(char_dir, "README.md")
    if not os.path.exists(readme_path):
        name = g(c, "meta.name") or slug
        cid = g(c, "meta.character_id")
        role = g(c, "meta.role") or "PS2 Character"
        era_label = ERA.get(g(c, "meta.era_variant"), human(g(c, "meta.era_variant")))
        checklist = "\n".join(f"- [ ] {item}" for item in g(c, "consistency.drift_checklist", []))
        readme_md = (
            f"# {cid} — {name}\n\n"
            f"**Role:** {role}  \n"
            f"**Genre / Era:** {human(g(c, 'meta.genre_flavor')).title()} · {era_label}  \n"
            f"**Skin:** {g(c, 'skin.tone_description')} (Monk {g(c, 'skin.monk_scale')}, base `{g(c, 'skin.hex_base')}`)\n\n"
            f"## Files\n"
            f"- Source Spec: [{slug}.json]({slug}.json)\n"
            f"- Compiled Prompts: [{slug}.compiled.json]({slug}.compiled.json)\n"
            f"- Pics: `pics/`\n\n"
            f"## Drift Checklist\n{checklist}\n"
        )
        with open(readme_path, "w") as f:
            f.write(readme_md)

    print(json.dumps(out, indent=2))
    if warnings:
        print("\nWARNINGS:")
        for w in warnings:
            print(" -", w)
    print("\nCharacter folder:", char_dir)
    print("Pics folder:     ", pics_dir)
    print("README:          ", readme_path)
    print("Written:         ", path)


if __name__ == "__main__":
    main()
