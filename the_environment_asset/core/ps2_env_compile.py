#!/usr/bin/env python3
"""PS2 environment prompt compiler (v2.0).

Usage:
  python3 the_environment_asset/core/ps2_env_compile.py environment.json [--strict-refs]

Merges your environment file over ps2_environment_template.json, validates it
(including schema enums, hex colours, real-place consent & commercial signage/logo
gates), auto-creates the_environment_asset/<env_name>/ + pics/ + README.md, and
compiles the JSON into:
  - micro_77_token_safe (hard-capped <= 77 est. tokens)
  - short / medium / long prompts
  - establishing_shot (hero empty master plate, zero people/UI)
  - angle_variant (for generating reverse/detail angles referencing the hero plate)
  - isometric_cutaway (3D low-poly cutaway floorplan map to lock room layout)
  - video_ambience (long + ambient world motion & soundscape)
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
ENV_ROOT = os.path.dirname(HERE)

LOCATION_TYPES = {"interior", "exterior_urban", "exterior_nature", "hybrid"}
PLACE_TYPES = {"fictional", "public_space_real", "private_property_real", "licensed_location"}
SIGNAGE_POLICIES = {"blank", "generic_invented", "original_owned", "reference_personal_use_only"}
REF_MODES = {"none_original_design", "reference_image"}
SOCIAL_MODES = {"full_9_16", "4_3_crt_in_9_16", "widescreen_16_9"}
TIMES_OF_DAY = {"dawn", "day", "dusk", "night", "midnight"}
WEATHERS = {"clear", "overcast", "fog", "light_rain", "heavy_rain", "snow"}
FOG_DENSITIES = {"none", "light", "medium", "heavy"}
ANGLES = {"wide_establishing", "reverse_angle", "corner_detail", "dialogue_ots_plate", "isometric_cutaway"}
ERA = {
    "early_2000_2002": "early PS2 (2000-2002)",
    "mid_2003_2004": "mid PS2 (2003-2004)",
    "late_2005_2006": "late PS2 (2005-2006)",
}
PS2_WEATHER_DEFAULTS = {
    "clear": "clear retro air with static painted skybox",
    "overcast": "flat overcast ambient light with muted grey skybox",
    "fog": "thick PS2 distance fog swallowing background geometry",
    "light_rain": "diagonal white translucent PS2 rain streaks, dark matte damp surfaces with simple blurry mirrored sheen, flat ring ripples on puddles",
    "heavy_rain": "dense diagonal white PS2 rain streak cards, heavy mist fog, dark wet surfaces with simple low-res planar reflection hack",
    "snow": "slow falling flat white pixel snow particles and low-res painted snowdrifts",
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


def env_slug(e, fallback_stem="environment"):
    raw = g(e, "meta.name") or g(e, "meta.environment_id") or fallback_stem
    slug = re.sub(r"[^a-z0-9]+", "_", str(raw).strip().lower()).strip("_")
    return slug or fallback_stem


def load_merged(env):
    with open(os.path.join(HERE, "ps2_environment_template.json")) as f:
        tmpl = strip_hints(json.load(f))
    return merge(tmpl, strip_hints(env))


# ---------- reference manifest & prompt bindings ----------
def manifest(e):
    m = []
    for i, p in enumerate(g(e, "location_reference.reference_images", []), 1):
        m.append({"slot": f"location_{i}", "role": "real-place spatial layout and material cues only", "file": p})
    for i, P in enumerate(g(e, "hero_props", []), 1):
        if P.get("reference_image"):
            slot = P.get("slot") or f"prop_{i}"
            m.append({
                "slot": slot,
                "role": f"prop shape and colour ({P.get('item', slot)})",
                "file": P["reference_image"],
            })
    for i, F in enumerate(g(e, "food_and_consumables", []), 1):
        if F.get("reference_image"):
            slot = F.get("slot") or f"food_{i}"
            m.append({
                "slot": slot,
                "role": f"food/consumable shape and colour ({F.get('item', slot)})",
                "file": F["reference_image"],
            })
    return m


def item_ref_instructions(e):
    lines = []
    for i, P in enumerate(g(e, "hero_props", []), 1):
        if P.get("reference_image"):
            slot = P.get("slot") or f"prop_{i}"
            item = P.get("item") or slot
            trans = human(P.get("ps2_translation", "blocky_low_poly_mesh"))
            lines.append(
                f"match [{slot}] reference image for {item} shape and colour, simplified into PS2 {trans}"
            )
    for i, F in enumerate(g(e, "food_and_consumables", []), 1):
        if F.get("reference_image"):
            slot = F.get("slot") or f"food_{i}"
            item = F.get("item") or slot
            trans = human(F.get("ps2_translation", "chunky_food_wedge_64px_tex"))
            lines.append(
                f"match [{slot}] reference image for {item}, simplified into PS2 {trans} with blurry painted texture"
            )
    return "; ".join(lines)


def short_ref_hint(e):
    m = manifest(e)
    if not m:
        return ""
    slots = ", ".join(r["slot"] for r in m)
    return f"use attached refs ({slots}) stylized as PS2 low-poly"


# ---------- validation and rights gates ----------
def _check_hex(errs, label, val):
    if val not in ("", None) and not HEX_RE.match(str(val)):
        errs.append(f"invalid hex colour for {label}: '{val}' (expected #RRGGBB)")


def validate(e, base_dir=HERE, strict_refs=False):
    errs = []
    warnings = []

    required = [
        "meta.environment_id",
        "meta.name",
        "architecture.footprint",
        "architecture.floor.material",
        "architecture.floor.color_hex",
        "architecture.walls.material",
        "architecture.walls.color_hex",
        "atmosphere.lighting.key_light_hex",
        "atmosphere.fog.color_hex",
        "palette.primary",
    ]
    for p in required:
        if g(e, p) in ("", None):
            errs.append(f"missing required field: {p}")

    # Enum checks
    for field, valid in [
        ("meta.location_type", LOCATION_TYPES),
        ("meta.era_variant", ERA),
        ("safety_and_rights.place_type", PLACE_TYPES),
        ("safety_and_rights.signage_policy", SIGNAGE_POLICIES),
        ("location_reference.mode", REF_MODES),
        ("render_target.social_framing_mode", SOCIAL_MODES),
        ("atmosphere.time_of_day", TIMES_OF_DAY),
        ("atmosphere.weather", WEATHERS),
        ("atmosphere.fog.density", FOG_DENSITIES),
        ("camera_and_framing.angle", ANGLES),
    ]:
        val = g(e, field)
        if val and val not in valid:
            errs.append(f"invalid {field}: '{val}' (expected one of {', '.join(sorted(valid))})")

    strength = g(e, "location_reference.strength", None)
    if strength is not None and (isinstance(strength, bool) or not isinstance(strength, (int, float)) or not (0.0 <= float(strength) <= 1.0)):
        errs.append(f"location_reference.strength must be a number between 0.0 and 1.0 (got {strength!r})")

    # Hex checks
    for field in [
        "architecture.floor.color_hex",
        "architecture.walls.color_hex",
        "architecture.ceiling_or_overhang.color_hex",
        "atmosphere.lighting.key_light_hex",
        "atmosphere.lighting.ambient_hex",
        "atmosphere.lighting.shadow_tint_hex",
        "atmosphere.fog.color_hex",
        "palette.primary",
        "palette.secondary",
        "palette.accent",
        "palette.fog",
    ]:
        _check_hex(errs, field, g(e, field))

    for i, P in enumerate(g(e, "hero_props", [])):
        _check_hex(errs, f"hero_props[{i}].color_hex", P.get("color_hex"))
    for i, F in enumerate(g(e, "food_and_consumables", [])):
        _check_hex(errs, f"food_and_consumables[{i}].color_hex", F.get("color_hex"))

    # Safety, privacy & commercial rights gates
    pt = g(e, "safety_and_rights.place_type")
    commercial = g(e, "safety_and_rights.commercial_use") is True
    spol = g(e, "safety_and_rights.signage_policy")
    mode = g(e, "location_reference.mode")

    if pt == "private_property_real" and g(e, "safety_and_rights.consent_confirmed") is not True:
        errs.append("real private property requires consent_confirmed = true")
    if mode == "reference_image":
        if pt == "fictional":
            errs.append("location_reference.mode = reference_image requires a real place_type (public_space_real, private_property_real, licensed_location)")
        if not g(e, "location_reference.reference_images", []):
            errs.append("reference_image mode needs at least one file in location_reference.reference_images")
        if g(e, "safety_and_rights.strip_bystanders_and_plates") is not True:
            errs.append("real-place reference_image mode requires strip_bystanders_and_plates = true")

    if commercial and spol == "reference_personal_use_only":
        errs.append("signage_policy reference_personal_use_only cannot be combined with commercial_use")

    for group_name in ("hero_props", "food_and_consumables"):
        for item in g(e, group_name, []):
            ov = item.get("logo_policy_override")
            if ov:
                if ov not in SIGNAGE_POLICIES:
                    errs.append(f"{group_name} '{item.get('item')}': invalid logo_policy_override '{ov}'")
                elif ov == "reference_personal_use_only" and commercial:
                    errs.append(f"{group_name} '{item.get('item')}': personal-use logos cannot be used commercially")

    # Reference file existence check
    slug = env_slug(e)
    search_dirs = [base_dir, os.path.join(ENV_ROOT, slug), os.path.join(ENV_ROOT, slug, "pics")]
    for ref in manifest(e):
        fpath = ref["file"]
        found = os.path.exists(fpath) if os.path.isabs(fpath) else any(os.path.exists(os.path.join(d, fpath)) for d in search_dirs)
        if not found:
            msg = f"reference image for slot '{ref['slot']}' not found: {fpath}"
            if strict_refs:
                errs.append(msg)
            else:
                warnings.append(msg)

    return errs, warnings


# ---------- compile sections ----------
def sections(e):
    s = {}
    t = g(e, "ps2_technical.scene_triangle_budget")
    wf_px = g(e, "ps2_technical.texture.wall_floor_px")
    hp_px = g(e, "ps2_technical.texture.hero_prop_px")
    sp_px = g(e, "ps2_technical.texture.small_prop_px")
    genre = human(g(e, "meta.genre_flavor"))
    era_label = ERA.get(g(e, "meta.era_variant"), human(g(e, "meta.era_variant")))

    s["style_short"] = (
        f"PS2-era 3D {genre} game environment, {era_label}, low-poly ~{t} triangles, "
        f"{wf_px}px repeating blurry textures, vertex-lit baked shadows, matte surfaces, no PBR, aliased edges, 480i CRT"
    )
    s["style_core"] = (
        f"PS2-era 3D {genre} game environment render, {era_label} look, low-poly scene of about {t} triangles, "
        f"{g(e, 'ps2_technical.geometry.architecture_style')}, {g(e, 'ps2_technical.geometry.curves_and_pipes')}, "
        f"{g(e, 'ps2_technical.geometry.scale_bias')}, {g(e, 'ps2_technical.geometry.alpha_cards')}, "
        f"painted-on {', '.join(g(e, 'ps2_technical.geometry.painted_on_detail', []))}, "
        f"{wf_px}px wall/floor and {hp_px}px/{sp_px}px prop textures with {g(e, 'ps2_technical.texture.filtering')}, "
        f"{g(e, 'ps2_technical.texture.tiling')}, colour banding, "
        f"{human(g(e, 'ps2_technical.shading.lighting_model'))}, {g(e, 'ps2_technical.shading.light_count')} lights only, "
        f"no global illumination, no PBR, no normal maps, {g(e, 'ps2_technical.shading.baked_shadows')}, "
        f"{g(e, 'ps2_technical.shading.surface_finish')}, {g(e, 'ps2_technical.shading.emissive_style')}, "
        f"jagged aliased edges, {g(e, 'ps2_technical.output.crt_scanlines')}, {g(e, 'ps2_technical.output.bloom')}"
    )
    s["style_extra"] = f"artifacts: {', '.join(g(e, 'ps2_technical.artifacts', []))}"

    s["landmarks"] = "; ".join(g(e, "consistency.landmark_lock_tokens", []))

    # Location reference (real place)
    lr = g(e, "location_reference")
    if g(lr, "mode") == "reference_image":
        anchors = g(lr, "spatial_anchors", {})
        anchor_txt = "; ".join(f"{human(k)}: {v}" for k, v in anchors.items() if v)
        s["loc_ref"] = (
            f"environment layout and materials taken from attached [location_1] reference image(s) at strength {g(lr, 'strength')}, "
            f"keeping these spatial anchors: {anchor_txt}. {g(lr, 'ps2_stylization_floor')}"
        )
    else:
        s["loc_ref"] = ""

    # Architecture & surfaces
    fl = g(e, "architecture.floor")
    wl = g(e, "architecture.walls")
    cl = g(e, "architecture.ceiling_or_overhang")
    s["arch_short"] = j(
        g(e, "architecture.footprint"),
        f"{g(fl, 'color_description')} {g(fl, 'material')} floor {g(fl, 'color_hex')}".strip(),
        f"{g(wl, 'color_description')} {g(wl, 'material')} walls {g(wl, 'color_hex')}".strip(),
    )
    s["arch"] = j(
        f"{human(g(e, 'meta.location_type'))} space: {g(e, 'architecture.footprint')}",
        j(f"floor: {g(fl, 'color_description')} {g(fl, 'material')} {g(fl, 'color_hex')}", g(fl, "tiling_look"), g(fl, "wear")),
        j(f"walls: {g(wl, 'color_description')} {g(wl, 'material')} {g(wl, 'color_hex')}", g(wl, "trim"), g(wl, "painted_features")),
        j(f"ceiling: {g(cl, 'style')} {g(cl, 'color_hex')}", g(cl, "fixtures")) if g(cl, "style") else "",
        f"boundaries: {g(e, 'architecture.boundaries')}",
    )

    # Atmosphere, weather, fog, skybox, lighting
    weather = g(e, "atmosphere.weather", "clear")
    w_trans = g(e, "atmosphere.ps2_weather_translation") or PS2_WEATHER_DEFAULTS.get(weather, "")
    lt = g(e, "atmosphere.lighting")
    fg = g(e, "atmosphere.fog")
    sky = g(e, "atmosphere.skybox")

    s["atmo_short"] = j(
        f"{g(e, 'atmosphere.time_of_day')}, {human(weather)}",
        f"{g(lt, 'key_light_description')} key light {g(lt, 'key_light_hex')}".strip(),
        f"{g(fg, 'density')} {g(fg, 'color_description')} fog {g(fg, 'color_hex')}".strip(),
    )
    s["atmo"] = j(
        f"time: {g(e, 'atmosphere.time_of_day')}",
        f"weather: {human(weather)} ({w_trans})",
        f"lighting: {g(lt, 'mood')}, key light {g(lt, 'key_light_description')} {g(lt, 'key_light_hex')}, ambient {g(lt, 'ambient_hex')}, shadows {g(lt, 'shadow_tint_hex')}",
        f"fog: {g(fg, 'density')} {g(fg, 'color_description')} distance fog {g(fg, 'color_hex')}, {g(fg, 'draw_distance')}",
        f"skybox: {g(sky, 'style')}" if g(sky, "visible") is True else "",
    )

    # Hero props (sparse authentic PS2 list)
    props = [P for P in g(e, "hero_props", []) if P.get("item")]
    s["props_short"] = ", ".join(f"{P.get('color_description', '')} {P['item']}".strip() for P in props[:4])
    s["props"] = "hero props (sparse PS2 set): " + "; ".join(
        j(
            f"{P.get('color_description', '')} {P['item']} {P.get('color_hex', '')}".strip(),
            P.get("placement"),
            human(P.get("ps2_translation", "blocky_low_poly_mesh")),
            P.get("wear"),
        )
        for P in props
    ) if props else ""

    # Food & consumables
    foods = [F for F in g(e, "food_and_consumables", []) if F.get("item")]
    s["food_short"] = ", ".join(F["item"] for F in foods[:3])
    s["food"] = "PS2 food/consumables: " + "; ".join(
        j(
            f"{F.get('color_description', '')} {F['item']} {F.get('color_hex', '')}".strip(),
            F.get("placement"),
            human(F.get("ps2_translation", "chunky_food_wedge_64px_tex")),
            F.get("wear"),
        )
        for F in foods
    ) if foods else ""

    # Signage
    sig_items = g(e, "signage_and_decals.items", [])
    s["signage"] = j(
        ("signage: " + ", ".join(sig_items)) if sig_items else "",
        g(e, "signage_and_decals.text_treatment"),
    )

    s["item_refs"] = item_ref_instructions(e)
    s["ref_hint_short"] = short_ref_hint(e)

    s["palette"] = (
        f"limited world palette: primary {g(e, 'palette.primary')}, secondary {g(e, 'palette.secondary')}, "
        f"accent {g(e, 'palette.accent')}, fog {g(e, 'palette.fog')}, "
        f"max {g(e, 'palette.max_colors')} colours, {g(e, 'palette.saturation')} saturation"
    )

    # Camera & empty-set framing
    empty_rule = "completely empty set, zero people, zero characters, zero HUD or UI" if g(e, "render_target.empty_set") is True else ""
    social_mode = g(e, "render_target.social_framing_mode", "full_9_16")
    framing_txt = {
        "full_9_16": "9:16 vertical full-bleed social frame",
        "4_3_crt_in_9_16": "9:16 vertical canvas with authentic 4:3 PS2 CRT game viewport inside",
        "widescreen_16_9": "16:9 widescreen game frame",
    }.get(social_mode, g(e, "render_target.aspect_ratio"))

    s["camera"] = j(
        f"{human(g(e, 'camera_and_framing.angle'))} shot",
        g(e, "camera_and_framing.camera_height"),
        g(e, "camera_and_framing.lens"),
        g(e, "camera_and_framing.composition"),
        framing_txt,
        empty_rule,
        g(e, "render_target.staging_zone_clear"),
    )
    s["angle_variant_setup"] = j(
        "same exact PS2 environment as attached hero establishing reference image, camera rotated to alternate angle (reverse view or corner detail), keep identical wall/floor textures, lighting hexes, fog, and prop positions",
        framing_txt,
        empty_rule,
    )
    s["cutaway_setup"] = j(
        "PS2 low-poly 3D isometric cutaway diorama map of this entire environment showing all walls, floorplan, doors, windows, and hero prop positions at once on flat neutral dark grey #2A2A30 backdrop",
        empty_rule,
    )
    s["ambience"] = j(
        f"{g(e, 'ambient_motion_and_audio.fps')} fps",
        f"camera: {g(e, 'ambient_motion_and_audio.camera_motion')}",
        f"motion: {g(e, 'ambient_motion_and_audio.world_motion')}",
        f"sound: {g(e, 'ambient_motion_and_audio.soundscape')}",
        g(e, "ambient_motion_and_audio.loop_style"),
    )
    return s


def build_micro(e, max_tokens=77):
    lock_bits = g(e, "consistency.landmark_lock_tokens", [])[:2]
    candidates = [
        "PS2 3D game environment, low-poly, 256px repeating textures, baked shadows, matte, fog, CRT, empty set no people",
        f"{g(e, 'meta.name')}, {g(e, 'atmosphere.time_of_day')}, {human(g(e, 'atmosphere.weather'))}",
        f"fog {g(e, 'atmosphere.fog.color_hex')}",
        "; ".join(lock_bits),
        short_ref_hint(e),
    ]
    kept = []
    for part in candidates:
        if not part:
            continue
        trial = j(*kept, part)
        if est_tokens(trial) <= max_tokens:
            kept.append(part)
        else:
            rem_words = int(max_tokens / 1.35) - len(j(*kept).split())
            if rem_words >= 3:
                kept.append(" ".join(part.split()[:rem_words]))
            break
    out = j(*kept)
    while est_tokens(out) > max_tokens and " " in out:
        out = out.rsplit(" ", 1)[0].rstrip(",; ")
    return out


def negatives(e):
    neg = list(g(e, "negative", []))
    pol = g(e, "safety_and_rights.signage_policy")
    if pol == "blank":
        neg += ["brand logos", "readable brand text", "real storefront names"]
    if g(e, "safety_and_rights.strip_bystanders_and_plates") is True:
        neg += ["bystanders", "readable license plates"]
    # Deduplicate preserving order
    seen = set()
    clean = []
    for item in neg:
        if item.lower() not in seen:
            seen.add(item.lower())
            clean.append(item)
    return ", ".join(clean)


def compile_environment(e, warnings=None):
    s = sections(e)
    micro = build_micro(e, max_tokens=77)
    short = j(
        s["style_short"], s["landmarks"], s["arch_short"], s["atmo_short"],
        s["props_short"], s["food_short"], s["ref_hint_short"], "empty set no people",
    )
    medium = j(
        s["style_core"], s["loc_ref"], s["landmarks"], s["arch"], s["atmo"],
        s["props"], s["food"], s["item_refs"], s["palette"], s["camera"],
    )
    long_ = j(
        s["style_core"], s["style_extra"], s["loc_ref"], s["landmarks"], s["arch"], s["atmo"],
        s["props"], s["food"], s["signage"], s["item_refs"], s["palette"], s["camera"],
    )
    establishing = long_
    angle_variant = j(
        s["angle_variant_setup"], s["style_core"], s["landmarks"], s["arch"], s["atmo"],
        s["props"], s["food"], s["item_refs"], s["palette"],
    )
    cutaway = j(
        s["cutaway_setup"], s["style_core"], s["landmarks"], s["arch"],
        s["props"], s["food"], s["palette"],
    )
    video = j(long_, s["ambience"])

    all_prompts = {
        "micro": micro,
        "short": short,
        "medium": medium,
        "long": long_,
        "establishing_shot": establishing,
        "angle_variant": angle_variant,
        "isometric_cutaway": cutaway,
        "video_ambience": video,
    }
    wc = lambda t: len(t.split())
    return {
        "schema_version": g(e, "schema_version", "2.0"),
        "environment_id": g(e, "meta.environment_id"),
        "prompts": {
            "micro_77_token_safe": micro,
            "short": short,
            "medium": medium,
            "long": long_,
            "establishing_shot": establishing,
            "angle_variant": angle_variant,
            "isometric_cutaway": cutaway,
            "video_ambience": video,
        },
        "negative_prompt": negatives(e),
        "reference_manifest": manifest(e),
        "warnings": warnings or [],
        "stats": {
            "words": {k: wc(v) for k, v in all_prompts.items()},
            "approx_tokens": {k: est_tokens(v) for k, v in all_prompts.items()},
            "micro_within_77_tokens": est_tokens(micro) <= 77,
        },
        "drift_checklist": g(e, "consistency.drift_checklist", []),
    }


def main():
    parser = argparse.ArgumentParser(description="Compile a PS2 environment JSON into tiered prompts.")
    parser.add_argument("environment_json", help="Path to environment JSON file")
    parser.add_argument(
        "--strict-refs",
        action="store_true",
        help="Block compilation if any reference_image path does not exist on disk",
    )
    args = parser.parse_args()

    with open(args.environment_json) as f:
        env = json.load(f)
    e = load_merged(env)
    base_dir = os.path.dirname(os.path.abspath(args.environment_json))
    errs, warnings = validate(e, base_dir=base_dir, strict_refs=args.strict_refs)
    if errs:
        print("BLOCKED:")
        for err in errs:
            print(" -", err)
        sys.exit(2)

    out = compile_environment(e, warnings=warnings)
    fallback_stem = os.path.splitext(os.path.basename(args.environment_json))[0]
    slug = env_slug(e, fallback_stem=fallback_stem)
    env_dir = os.path.join(ENV_ROOT, slug)
    pics_dir = os.path.join(env_dir, "pics")
    os.makedirs(pics_dir, exist_ok=True)

    src_dest = os.path.join(env_dir, f"{slug}.json")
    if os.path.abspath(args.environment_json) != os.path.abspath(src_dest):
        with open(src_dest, "w") as f:
            json.dump(env, f, indent=2)

    path = os.path.join(env_dir, f"{slug}.compiled.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2)

    readme_path = os.path.join(env_dir, "README.md")
    if not os.path.exists(readme_path):
        name = g(e, "meta.name") or slug
        eid = g(e, "meta.environment_id")
        era_label = ERA.get(g(e, "meta.era_variant"), human(g(e, "meta.era_variant")))
        checklist = "\n".join(f"- [ ] {item}" for item in g(e, "consistency.drift_checklist", []))
        readme_md = (
            f"# {eid} — {name}\n\n"
            f"**Type / Era:** {human(g(e, 'meta.location_type')).title()} · {era_label}  \n"
            f"**Atmosphere:** {g(e, 'atmosphere.time_of_day')} · {human(g(e, 'atmosphere.weather'))} · Fog `{g(e, 'atmosphere.fog.color_hex')}`\n\n"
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
    print("\nEnvironment folder:", env_dir)
    print("Pics folder:       ", pics_dir)
    print("README:            ", readme_path)
    print("Written:           ", path)


if __name__ == "__main__":
    main()
