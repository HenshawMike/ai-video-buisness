#!/usr/bin/env python3
"""PS2 Blender Capture Runner — validates capture JSON, invokes headless Blender, and stitches a 4-view turnaround sheet."""
import argparse
import copy
import json
import os
import shutil
import subprocess
import sys

from PIL import Image

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_ROOT = os.path.dirname(CORE_DIR)
STUDIO_ROOT = os.path.dirname(ENGINE_ROOT)
TEMPLATE_PATH = os.path.join(CORE_DIR, "ps2_blender_capture_template.json")
BLENDER_SCRIPT = os.path.join(CORE_DIR, "blender_capture_rig.py")


def deep_merge(base, override):
    out = copy.deepcopy(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def build_turnaround_sheet(out_dir, view_names, sheet_path, bg_hex="#808080"):
    imgs = []
    for vn in view_names:
        p = os.path.join(out_dir, f"{vn}.png")
        if os.path.isfile(p):
            imgs.append(Image.open(p).convert("RGB"))
    if not imgs:
        return None
    w, h = imgs[0].size
    sheet = Image.new("RGB", (w * len(imgs), h), bg_hex)
    for i, im in enumerate(imgs):
        if im.size != (w, h):
            im = im.resize((w, h), Image.Resampling.BILINEAR)
        sheet.paste(im, (i * w, 0))
    sheet.save(sheet_path, quality=94)
    return sheet_path


def main():
    parser = argparse.ArgumentParser(description="Capture exhaustive PS2 multi-angle images from a 3D asset via headless Blender.")
    parser.add_argument("capture_json", help="Path to capture spec JSON")
    parser.add_argument("--dry-run", action="store_true", help="Validate config and print resolved Blender command without running Blender")
    args = parser.parse_args()

    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        template = json.load(f)
    with open(args.capture_json, "r", encoding="utf-8") as f:
        user_cfg = json.load(f)

    cfg = deep_merge(template, user_cfg)
    ps2 = cfg["ps2_render_settings"]
    if ps2.get("allow_health_bars") or ps2.get("allow_game_hud"):
        print("[ERROR] Clean-frame guardrail: health bars / game HUD are disabled.", file=sys.stderr)
        sys.exit(1)

    slug = cfg.get("asset_slug") or "unnamed_asset"
    out_dir = cfg.get("output_dir") or os.path.join(ENGINE_ROOT, "captures", slug)
    if not os.path.isabs(out_dir):
        out_dir = os.path.join(STUDIO_ROOT, out_dir)
    cfg["output_dir"] = out_dir

    model_path = cfg.get("source_model_path", "")
    if model_path and not os.path.isabs(model_path):
        model_path = os.path.join(STUDIO_ROOT, model_path)
    cfg["source_model_path"] = model_path

    os.makedirs(out_dir, exist_ok=True)
    resolved_cfg_path = os.path.join(out_dir, f"{slug}.capture.resolved.json")
    with open(resolved_cfg_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

    blender_bin = shutil.which("blender")
    cmd = [blender_bin or "blender", "--background", "--python", BLENDER_SCRIPT, "--", resolved_cfg_path]

    if args.dry_run:
        print(json.dumps({
            "status": "DRY_RUN_OK",
            "blender_installed": bool(blender_bin),
            "angles_count": len(cfg["camera_pack"]["angles"]),
            "output_dir": os.path.relpath(out_dir, STUDIO_ROOT),
            "command": " ".join(cmd),
        }, indent=2))
        return

    if not blender_bin:
        print(
            "[ERROR] Blender is not installed on PATH yet.\n"
            "Install on Arch Linux with:\n"
            "  sudo pacman -S blender\n"
            "or via Flatpak:\n"
            "  flatpak install flathub org.blender.Blender",
            file=sys.stderr,
        )
        sys.exit(2)

    if not os.path.isfile(model_path):
        print(f"[ERROR] 3D model file not found: {model_path}", file=sys.stderr)
        sys.exit(1)

    subprocess.run(cmd, check=True)

    if cfg["camera_pack"].get("build_4view_turnaround_sheet", True):
        sheet_out = os.path.join(out_dir, f"{slug}_turnaround_sheet.jpg")
        built = build_turnaround_sheet(
            out_dir,
            cfg["camera_pack"].get("sheet_views", ["front", "three_quarter_right", "right_profile", "back"]),
            sheet_out,
            bg_hex=ps2.get("background_hex", "#808080"),
        )
        if built:
            print(f"[BLENDER CAPTURE] Built 4-view PS2 turnaround sheet -> {built}")


if __name__ == "__main__":
    main()
