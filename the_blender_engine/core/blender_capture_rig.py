#!/usr/bin/env python3
"""Headless Blender script: exhaustively captures 3D assets (GLB/FBX/OBJ/BLEND) from locked PS2 camera angles.

Invoked via:
    blender --background --python the_blender_engine/core/blender_capture_rig.py -- path/to/capture.json
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector


def parse_args():
    argv = sys.argv
    if "--" not in argv:
        raise SystemExit("Usage: blender --background --python blender_capture_rig.py -- <capture.json>")
    idx = argv.index("--") + 1
    if idx >= len(argv):
        raise SystemExit("Missing capture.json path after '--'")
    return argv[idx]


def hex_to_rgba(hex_str):
    h = hex_str.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    return (r, g, b, 1.0)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_asset(model_path):
    ext = os.path.splitext(model_path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=model_path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=model_path)
    elif ext == ".obj":
        if hasattr(bpy.ops.wm, "obj_import"):
            bpy.ops.wm.obj_import(filepath=model_path)
        else:
            bpy.ops.import_scene.obj(filepath=model_path)
    elif ext == ".blend":
        with bpy.data.libraries.load(model_path, link=False) as (data_from, data_to):
            data_to.objects = data_from.objects
        for obj in data_to.objects:
            if obj is not None:
                bpy.context.collection.objects.link(obj)
    else:
        raise ValueError(f"Unsupported 3D model format: {ext}")


def apply_ps2_matte_materials(disable_specular=True):
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                if "Roughness" in node.inputs:
                    node.inputs["Roughness"].default_value = 0.92
                if disable_specular:
                    for spec_name in ("Specular IOR Level", "Specular"):
                        if spec_name in node.inputs:
                            node.inputs[spec_name].default_value = 0.08
                if "Metallic" in node.inputs and node.inputs["Metallic"].default_value > 0.4:
                    node.inputs["Metallic"].default_value = 0.25


def compute_mesh_bounds():
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("No mesh objects found in imported 3D asset.")
    min_v = Vector((1e9, 1e9, 1e9))
    max_v = Vector((-1e9, -1e9, -1e9))
    for obj in meshes:
        for corner in obj.bound_box:
            wc = obj.matrix_world @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)
    center = (min_v + max_v) * 0.5
    size = max_v - min_v
    radius = max(size.x, size.y, size.z) * 0.5
    return min_v, max_v, center, size, max(radius, 0.1)


def setup_world_and_lights(cfg, center, radius):
    scene = bpy.context.scene
    ps2 = cfg["ps2_render_settings"]
    light_cfg = cfg["lighting"]

    engine = ps2.get("render_engine", "BLENDER_WORKBENCH")
    if engine == "BLENDER_WORKBENCH":
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "TEXTURE"
    else:
        scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items else "BLENDER_EEVEE"

    scene.render.resolution_x = int(ps2.get("resolution_x", 1024))
    scene.render.resolution_y = int(ps2.get("resolution_y", 1024))
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = bool(ps2.get("transparent_bg", False))
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("PS2World")
    scene.world = world
    world.use_nodes = True
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs[0].default_value = hex_to_rgba(ps2.get("background_hex", "#808080"))
        bg_node.inputs[1].default_value = float(light_cfg.get("ambient_strength", 0.45))

    # Key light
    key_data = bpy.data.lights.new(name="PS2_Key", type="SUN")
    key_data.energy = float(light_cfg.get("key_light_energy", 2.4))
    key_obj = bpy.data.objects.new(name="PS2_Key", object_data=key_data)
    key_obj.rotation_euler = (math.radians(48), 0.0, math.radians(-35))
    bpy.context.collection.objects.link(key_obj)

    # Fill light
    fill_data = bpy.data.lights.new(name="PS2_Fill", type="SUN")
    fill_data.energy = float(light_cfg.get("fill_light_energy", 1.0))
    fill_obj = bpy.data.objects.new(name="PS2_Fill", object_data=fill_data)
    fill_obj.rotation_euler = (math.radians(60), 0.0, math.radians(140))
    bpy.context.collection.objects.link(fill_obj)


def aim_camera(cam_obj, target):
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()


def main():
    cfg_path = parse_args()
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    model_path = cfg["source_model_path"]
    out_dir = cfg["output_dir"]
    os.makedirs(out_dir, exist_ok=True)

    clear_scene()
    import_asset(model_path)
    if cfg["ps2_render_settings"].get("matte_ps2_look", True):
        apply_ps2_matte_materials(cfg["ps2_render_settings"].get("disable_specular_pbr", True))

    min_v, max_v, center, size, radius = compute_mesh_bounds()
    setup_world_and_lights(cfg, center, radius)

    cam_data = bpy.data.cameras.new("PS2_Capture_Cam")
    cam_data.lens = float(cfg["camera_pack"].get("lens_mm", 50))
    cam_obj = bpy.data.objects.new("PS2_Capture_Cam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    fov = 2.0 * math.atan(18.0 / cam_data.lens)
    base_dist = (radius / math.sin(fov * 0.5)) * float(cfg["camera_pack"].get("padding_factor", 1.22))

    captured = []
    for ang in cfg["camera_pack"]["angles"]:
        name = ang["name"]
        az = math.radians(float(ang.get("azimuth_deg", 0)))
        el = math.radians(float(ang.get("elevation_deg", 4)))
        zoom = max(0.2, float(ang.get("zoom", 1.0)))
        dist = base_dist / zoom

        focus = Vector((center.x, center.y, center.z))
        if "focus_height_ratio" in ang:
            focus.z = min_v.z + size.z * float(ang["focus_height_ratio"])

        cam_obj.location = Vector((
            focus.x + dist * math.cos(el) * math.sin(az),
            focus.y - dist * math.cos(el) * math.cos(az),
            focus.z + dist * math.sin(el),
        ))
        aim_camera(cam_obj, focus)

        out_file = os.path.join(out_dir, f"{name}.png")
        bpy.context.scene.render.filepath = out_file
        bpy.ops.render.render(write_still=True)
        captured.append({"name": name, "path": out_file})
        print(f"[BLENDER CAPTURE] Rendered {name} -> {out_file}")

    manifest_path = os.path.join(out_dir, "capture_manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({
            "capture_id": cfg.get("capture_id"),
            "asset_name": cfg.get("asset_name"),
            "source_model_path": model_path,
            "captured_angles": captured,
        }, f, indent=2)
    print(f"[BLENDER CAPTURE] Done! Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
