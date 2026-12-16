#!/usr/bin/env python3
"""PS2 prop/object prompt compiler (v2.0).

Usage:
  python3 the_prop_engine/core/ps2_prop_compile.py prop.json [--strict-refs]

Merges your prop file over ps2_prop_template.json, validates it (enums, hexes,
commercial logo gates, real-object reference checks), auto-creates
the_prop_engine/<prop_name>/ + pics/ + README.md, and compiles:
  - micro_77_token_safe (hard-capped <= 77 est. tokens)
  - short / medium / long
  - prop_sheet (4-view front/three-quarter/side/back turnaround on #808080 grey)
  - hero_closeup (single isolated 3/4 hero asset render)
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
PROP_ROOT = os.path.dirname(HERE)

CATEGORIES = {"prop", "vehicle", "food", "electronics", "furniture", "product", "accessory"}
SOURCE_TYPES = {"fictional", "owned_object_real", "client_product_licensed", "generic_reference"}
LOGO_POLICIES = {"blank", "generic_invented", "original_owned", "reference_personal_use_only"}
REF_MODES = {"none_original_design", "reference_image"}
ERA = {
    "early_2000_2002": "early PS2 (2000-2002)",
    "mid_2003_2004": "mid PS2 (2003-2004)",
    "late_2005_2006": "late PS2 (2005-2006)",
}
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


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


def prop_slug(p, fallback_stem="prop"):
    raw = g(p, "meta.name") or g(p, "meta.prop_id") or fallback_stem
    slug = re.sub(r"[^a-z0-9]+", "_", str(raw).strip().lower()).strip("_")
    return slug or fallback_stem


def load_merged(prop):
    with open(os.path.join(HERE, "ps2_prop_template.json")) as f:
        tmpl = strip_hints(json.load(f))
    return merge(tmpl, strip_hints(prop))


def manifest(p):
    return [
        {"slot": f"object_{i}", "role": "object shape, colour and detail cues", "file": fpath}
        for i, fpath in enumerate(g(p, "object_reference.reference_images", []), 1)
    ]


def _check_hex(errs, label, val):
    if val not in ("", None) and not HEX_RE.match(str(val)):
        errs.append(f"invalid hex colour for {label}: '{val}' (expected #RRGGBB)")


def validate(p, base_dir=HERE, strict_refs=False):
    errs = []
    warnings = []

    required = [
        "meta.prop_id",
        "meta.name",
        "appearance.form_description",
        "appearance.primary_color_description",
        "appearance.primary_color_hex",
        "palette.primary",
    ]
    for path in required:
        if g(p, path) in ("", None):
            errs.append(f"missing required field: {path}")

    for field, valid in [
        ("meta.category", CATEGORIES),
        ("meta.era_variant", ERA),
        ("safety_and_rights.source_type", SOURCE_TYPES),
        ("safety_and_rights.logo_policy", LOGO_POLICIES),
        ("object_reference.mode", REF_MODES),
    ]:
        val = g(p, field)
        if val and val not in valid:
            errs.append(f"invalid {field}: '{val}' (expected one of {', '.join(sorted(valid))})")

    strength = g(p, "object_reference.strength", None)
    if strength is not None and (isinstance(strength, bool) or not isinstance(strength, (int, float)) or not (0.0 <= float(strength) <= 1.0)):
        errs.append(f"object_reference.strength must be a number between 0.0 and 1.0 (got {strength!r})")

    for field in [
        "appearance.primary_color_hex",
        "appearance.secondary_color_hex",
        "appearance.accent_color_hex",
        "palette.primary",
        "palette.secondary",
        "palette.accent",
        "palette.outline",
    ]:
        _check_hex(errs, field, g(p, field))

    commercial = g(p, "safety_and_rights.commercial_use") is True
    pol = g(p, "safety_and_rights.logo_policy")
    mode = g(p, "object_reference.mode")

    if commercial and pol == "reference_personal_use_only":
        errs.append("logo_policy reference_personal_use_only cannot be combined with commercial_use")
    if mode == "reference_image" and not g(p, "object_reference.reference_images", []):
        errs.append("reference_image mode needs at least one file in object_reference.reference_images")

    slug = prop_slug(p)
    search_dirs = [base_dir, os.path.join(PROP_ROOT, slug), os.path.join(PROP_ROOT, slug, "pics")]
    for ref in manifest(p):
        fpath = ref["file"]
        found = os.path.exists(fpath) if os.path.isabs(fpath) else any(os.path.exists(os.path.join(d, fpath)) for d in search_dirs)
        if not found:
            msg = f"reference image for slot '{ref['slot']}' not found: {fpath}"
            if strict_refs:
                errs.append(msg)
            else:
                warnings.append(msg)

    return errs, warnings


def sections(p):
    s = {}
    t = g(p, "ps2_technical.triangle_budget")
    px = g(p, "ps2_technical.texture_px")
    cat = human(g(p, "meta.category"))
    era_label = ERA.get(g(p, "meta.era_variant"), human(g(p, "meta.era_variant")))

    s["style_short"] = (
        f"PS2-era 3D game {cat} asset, {era_label}, low-poly ~{t} triangles, "
        f"{px}px blurry painted textures, vertex-lit baked shadows, matte finish, aliased edges, 480i CRT"
    )
    s["style_core"] = (
        f"PS2-era 3D game {cat} render, {era_label} look, low-poly model of about {t} triangles, "
        f"{g(p, 'ps2_technical.geometry.style')}, {g(p, 'ps2_technical.geometry.curves')}, "
        f"painted-on {', '.join(g(p, 'ps2_technical.geometry.painted_on_detail', []))}, "
        f"{px}px low-resolution textures with {g(p, 'ps2_technical.filtering')}, "
        f"{human(g(p, 'ps2_technical.shading.lighting'))} lighting, no global illumination, no PBR, "
        f"{g(p, 'ps2_technical.shading.surface_finish')}, {g(p, 'ps2_technical.shading.shadow')}, "
        f"jagged aliased edges, {g(p, 'ps2_technical.output.crt_feel')}"
    )
    s["lock"] = "; ".join(g(p, "consistency.prop_lock_tokens", []))

    ref = g(p, "object_reference")
    if g(ref, "mode") == "reference_image":
        anchors = g(ref, "anchors", {})
        atxt = "; ".join(f"{human(k)}: {v}" for k, v in anchors.items() if v)
        s["obj_ref"] = (
            f"object shape and details taken from attached [object_1] reference image(s) at strength {g(ref, 'strength')}, "
            f"keeping these anchors: {atxt}. {g(ref, 'ps2_stylization_floor')}"
        )
    else:
        s["obj_ref"] = ""

    ap = g(p, "appearance")
    s["app_short"] = j(
        g(p, "meta.name"),
        g(ap, "form_description"),
        f"{g(ap, 'primary_color_description')} {g(ap, 'primary_color_hex')}".strip(),
    )
    s["app"] = j(
        f"object: {g(p, 'meta.name')}, {g(ap, 'form_description')}",
        f"scale: {g(ap, 'scale_reference')}" if g(ap, "scale_reference") else "",
        f"material: {g(ap, 'material_look')}" if g(ap, "material_look") else "",
        f"primary colour: {g(ap, 'primary_color_description')} {g(ap, 'primary_color_hex')}",
        f"secondary colour: {g(ap, 'secondary_color_description')} {g(ap, 'secondary_color_hex')}" if g(ap, "secondary_color_hex") else "",
        f"accent colour: {g(ap, 'accent_color_description')} {g(ap, 'accent_color_hex')}" if g(ap, "accent_color_hex") else "",
        ("key details: " + ", ".join(g(ap, "key_details", []))) if g(ap, "key_details") else "",
        f"emissives: {g(ap, 'emissive_details')}" if g(ap, "emissive_details") else "",
        f"wear: {g(ap, 'wear')}" if g(ap, "wear") else "",
    )
    s["palette"] = (
        f"limited palette: {g(p, 'palette.primary')}, {g(p, 'palette.secondary')}, {g(p, 'palette.accent')}, "
        f"outline {g(p, 'palette.outline')}, max {g(p, 'palette.max_colors')} colours, {g(p, 'palette.saturation')} saturation"
    )
    views = ", ".join(human(v) for v in g(p, "render_target.views", ["front", "three_quarter", "side", "back"]))
    s["sheet_setup"] = j(
        f"orthographic PS2 3D game asset turnaround sheet, views: {views}",
        g(p, "render_target.sheet_background"),
        "even neutral lighting, all 4 views aligned side-by-side at identical scale",
    )
    s["closeup_setup"] = j(
        "single isolated three-quarter hero render of the PS2 3D game asset centered in frame",
        g(p, "render_target.sheet_background"),
        "even neutral lighting",
    )
    return s


def build_micro(p, max_tokens=77):
    lock_bits = g(p, "consistency.prop_lock_tokens", [])[:2]
    candidates = [
        "PS2 3D game prop, low-poly, 128px blurry textures, baked shadows, matte, aliased, CRT",
        f"{g(p, 'meta.name')}, {g(p, 'appearance.primary_color_description')} {g(p, 'appearance.primary_color_hex')}",
        "; ".join(lock_bits),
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


def negatives(p):
    neg = list(g(p, "negative", []))
    if g(p, "safety_and_rights.logo_policy") == "blank":
        neg += ["brand logos", "readable brand text"]
    return ", ".join(neg)


def compile_prop(p, warnings=None):
    s = sections(p)
    micro = build_micro(p, max_tokens=77)
    short = j(s["style_short"], s["lock"], s["app_short"], "neutral grey #808080 background")
    medium = j(s["style_core"], s["obj_ref"], s["lock"], s["app"], s["palette"])
    prop_sheet = j(s["sheet_setup"], s["style_core"], s["obj_ref"], s["lock"], s["app"], s["palette"])
    hero_closeup = j(s["closeup_setup"], s["style_core"], s["obj_ref"], s["lock"], s["app"], s["palette"])

    all_prompts = {
        "micro": micro,
        "short": short,
        "medium": medium,
        "prop_sheet": prop_sheet,
        "hero_closeup": hero_closeup,
    }
    wc = lambda t: len(t.split())
    return {
        "schema_version": g(p, "schema_version", "2.0"),
        "prop_id": g(p, "meta.prop_id"),
        "prompts": {
            "micro_77_token_safe": micro,
            "short": short,
            "medium": medium,
            "prop_sheet": prop_sheet,
            "hero_closeup": hero_closeup,
        },
        "negative_prompt": negatives(p),
        "reference_manifest": manifest(p),
        "warnings": warnings or [],
        "stats": {
            "words": {k: wc(v) for k, v in all_prompts.items()},
            "approx_tokens": {k: est_tokens(v) for k, v in all_prompts.items()},
            "micro_within_77_tokens": est_tokens(micro) <= 77,
        },
        "drift_checklist": g(p, "consistency.drift_checklist", []),
    }


def main():
    parser = argparse.ArgumentParser(description="Compile a PS2 prop/object JSON into tiered prompts.")
    parser.add_argument("prop_json", help="Path to prop JSON file")
    parser.add_argument("--strict-refs", action="store_true", help="Block if any reference_image is missing")
    args = parser.parse_args()

    with open(args.prop_json) as f:
        prop = json.load(f)
    p = load_merged(prop)
    base_dir = os.path.dirname(os.path.abspath(args.prop_json))
    errs, warnings = validate(p, base_dir=base_dir, strict_refs=args.strict_refs)
    if errs:
        print("BLOCKED:")
        for e in errs:
            print(" -", e)
        sys.exit(2)

    out = compile_prop(p, warnings=warnings)
    fallback_stem = os.path.splitext(os.path.basename(args.prop_json))[0]
    slug = prop_slug(p, fallback_stem=fallback_stem)
    prop_dir = os.path.join(PROP_ROOT, slug)
    pics_dir = os.path.join(prop_dir, "pics")
    os.makedirs(pics_dir, exist_ok=True)

    src_dest = os.path.join(prop_dir, f"{slug}.json")
    if os.path.abspath(args.prop_json) != os.path.abspath(src_dest):
        with open(src_dest, "w") as f:
            json.dump(prop, f, indent=2)

    path = os.path.join(prop_dir, f"{slug}.compiled.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2)

    readme_path = os.path.join(prop_dir, "README.md")
    if not os.path.exists(readme_path):
        name = g(p, "meta.name") or slug
        pid = g(p, "meta.prop_id")
        era_label = ERA.get(g(p, "meta.era_variant"), human(g(p, "meta.era_variant")))
        checklist = "\n".join(f"- [ ] {item}" for item in g(p, "consistency.drift_checklist", []))
        readme_md = (
            f"# {pid} — {name}\n\n"
            f"**Category / Era:** {human(g(p, 'meta.category')).title()} · {era_label}  \n"
            f"**Palette:** `{g(p, 'palette.primary')}` · `{g(p, 'palette.secondary')}` · `{g(p, 'palette.accent')}`\n\n"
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
    print("\nProp folder:", prop_dir)
    print("Pics folder:", pics_dir)
    print("README:     ", readme_path)
    print("Written:    ", path)


if __name__ == "__main__":
    main()
