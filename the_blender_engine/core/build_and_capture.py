#!/usr/bin/env python3
"""One-command PS2 Blender Character Builder + 9-Angle Capture Pipeline.

Usage:
    python3 the_blender_engine/core/build_and_capture.py the_character_engine/marco_vega/marco_vega.json
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_ROOT = os.path.dirname(CORE_DIR)
STUDIO_ROOT = os.path.dirname(ENGINE_ROOT)
BUILD_SCRIPT = os.path.join(CORE_DIR, "build_ps2_character_3d.py")
RUN_CAPTURE = os.path.join(CORE_DIR, "run_capture.py")


def main():
    parser = argparse.ArgumentParser(description="Build a 3D PS2 character (.blend + .glb) in Blender and capture all 9 angles + 4-view turnaround sheet.")
    parser.add_argument("character_json", help="Path to character JSON spec (e.g. the_character_engine/marco_vega/marco_vega.json)")
    args = parser.parse_args()

    char_json = os.path.abspath(args.character_json)
    if not os.path.isfile(char_json):
        print(f"[ERROR] Character JSON not found: {char_json}", file=sys.stderr)
        sys.exit(1)

    with open(char_json, "r", encoding="utf-8") as f:
        cdata = json.load(f)

    char_dir = os.path.dirname(char_json)
    slug = os.path.basename(char_dir)
    name = cdata.get("meta", {}).get("name") or cdata.get("name") or slug
    glb_path = os.path.join(char_dir, "3d", f"{slug}.glb")
    cap_out_dir = os.path.join(char_dir, "pics", "blender_captures")
    os.makedirs(cap_out_dir, exist_ok=True)

    capture_cfg_path = os.path.join(cap_out_dir, f"{slug}_capture.json")
    with open(capture_cfg_path, "w", encoding="utf-8") as f:
        json.dump({
            "capture_id": f"CAP-{slug.upper()}",
            "asset_name": f"{name} PS2 3D Model",
            "asset_slug": slug,
            "asset_type": "character",
            "source_model_path": os.path.relpath(glb_path, STUDIO_ROOT),
            "output_dir": os.path.relpath(cap_out_dir, STUDIO_ROOT),
        }, f, indent=2)

    blender_bin = shutil.which("blender")
    if not blender_bin:
        print(
            "[BLOCKED] Blender is not installed yet on this Arch Linux machine.\n"
            "Install it with:\n"
            "  sudo pacman -S blender\n"
            "Then re-run this exact command:\n"
            f"  python3 the_blender_engine/core/build_and_capture.py {os.path.relpath(char_json, STUDIO_ROOT)}",
            file=sys.stderr,
        )
        sys.exit(2)

    print(f"[1/2] Building 3D PS2 character mesh & rig for '{name}' in headless Blender...")
    subprocess.run([blender_bin, "--background", "--python", BUILD_SCRIPT, "--", char_json], check=True)

    print(f"[2/2] Capturing all 9 PS2 angles + 4-view turnaround sheet...")
    subprocess.run([sys.executable, RUN_CAPTURE, capture_cfg_path], check=True)
    print(f"DONE! 3D model + 9 PS2 captures saved under: {os.path.relpath(char_dir, STUDIO_ROOT)}")


if __name__ == "__main__":
    main()
