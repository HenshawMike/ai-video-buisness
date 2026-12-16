#!/usr/bin/env python3
"""Headless Blender script: procedurally builds a mid-PS2 (2003-2004) low-poly 3D character mesh + rig
from any `the_character_engine/<slug>/<slug>.json` spec, and exports both `.blend` and `.glb`.

Usage:
    blender --background --python the_blender_engine/core/build_ps2_character_3d.py -- path/to/character.json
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
        raise SystemExit("Usage: blender --background --python build_ps2_character_3d.py -- <character.json>")
    idx = argv.index("--") + 1
    if idx >= len(argv):
        raise SystemExit("Missing character.json path after '--'")
    return argv[idx]


def hex_to_rgba(hex_str, default=(0.5, 0.5, 0.5, 1.0)):
    if not hex_str or not isinstance(hex_str, str):
        return default
    h = hex_str.strip().lstrip("#")
    if len(h) != 6:
        return default
    # Convert sRGB hex to linear for Blender Principled BSDF
    def srgb_to_lin(c):
        return ((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92
    r = srgb_to_lin(int(h[0:2], 16) / 255.0)
    g = srgb_to_lin(int(h[2:4], 16) / 255.0)
    b = srgb_to_lin(int(h[4:6], 16) / 255.0)
    return (r, g, b, 1.0)


def make_ps2_material(name, hex_color, roughness=0.92, tattoo=False, skin_hex=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    for spec_name in ("Specular IOR Level", "Specular"):
        if spec_name in bsdf.inputs:
            bsdf.inputs[spec_name].default_value = 0.06

    if tattoo and skin_hex:
        # Procedural low-res painted-on black-and-grey PS2 tattoo sleeve over skin tone
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 14.0
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.65

        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.inputs["Scale"].default_value = 6.5
        wave.inputs["Distortion"].default_value = 4.5

        mix_pat = nt.nodes.new("ShaderNodeMix")
        mix_pat.data_type = "FLOAT"
        mix_pat.inputs["Factor"].default_value = 0.5
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(tex_coord.outputs["Object"], wave.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], mix_pat.inputs["A"])
        nt.links.new(wave.outputs["Fac"], mix_pat.inputs["B"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.36
        ramp.color_ramp.elements[0].color = (0.04, 0.045, 0.05, 1.0)
        ramp.color_ramp.elements[1].position = 0.62
        ramp.color_ramp.elements[1].color = hex_to_rgba(skin_hex)
        nt.links.new(mix_pat.outputs["Result"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = hex_to_rgba(hex_color)

    return mat


def assign_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    # PS2 faceted flat/crisp shading
    for poly in obj.data.polygons:
        poly.use_smooth = False


def add_cylinder(name, radius, depth, loc, rot=(0, 0, 0), scale=(1, 1, 1), verts=8, mat=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if mat:
        assign_mat(obj, mat)
    return obj


def add_cone(name, r1, r2, depth, loc, rot=(0, 0, 0), scale=(1, 1, 1), verts=8, mat=None):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if mat:
        assign_mat(obj, mat)
    return obj


def add_cube(name, size, loc, rot=(0, 0, 0), scale=(1, 1, 1), mat=None):
    bpy.ops.mesh.primitive_cube_add(size=size, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if mat:
        assign_mat(obj, mat)
    return obj


def add_ico(name, radius, loc, scale=(1, 1, 1), subdiv=2, mat=None):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=radius, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if mat:
        assign_mat(obj, mat)
    return obj


def build_armature(height_scale):
    bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
    arm_obj = bpy.context.active_object
    arm_obj.name = "PS2_Character_Rig"
    arm = arm_obj.data
    eb = arm.edit_bones
    eb.remove(eb[0])

    s = height_scale

    def bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head = Vector(head) * s
        b.tail = Vector(tail) * s
        if parent:
            b.parent = eb[parent]
        return b

    bone("Root", (0, 0, 0), (0, 0, 0.15))
    bone("Pelvis", (0, 0, 0.94), (0, 0, 1.06), "Root")
    bone("Spine", (0, 0, 1.06), (0, 0, 1.24), "Pelvis")
    bone("Chest", (0, 0, 1.24), (0, 0, 1.48), "Spine")
    bone("Neck", (0, 0, 1.48), (0, 0, 1.58), "Chest")
    bone("Head", (0, 0, 1.58), (0, 0, 1.82), "Neck")

    for side, sx in (("L", 1.0), ("R", -1.0)):
        bone(f"Shoulder_{side}", (sx * 0.08, 0, 1.44), (sx * 0.24, 0, 1.44), "Chest")
        bone(f"UpperArm_{side}", (sx * 0.24, 0, 1.44), (sx * 0.30, 0, 1.15), f"Shoulder_{side}")
        bone(f"Forearm_{side}", (sx * 0.30, 0, 1.15), (sx * 0.34, 0, 0.89), f"UpperArm_{side}")
        bone(f"Hand_{side}", (sx * 0.34, 0, 0.89), (sx * 0.36, 0, 0.77), f"Forearm_{side}")

        bone(f"Thigh_{side}", (sx * 0.11, 0, 0.94), (sx * 0.11, 0, 0.50), "Pelvis")
        bone(f"Shin_{side}", (sx * 0.11, 0, 0.50), (sx * 0.11, 0, 0.10), f"Thigh_{side}")
        bone(f"Foot_{side}", (sx * 0.11, 0, 0.10), (sx * 0.11, -0.18, 0.03), f"Shin_{side}")

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def main():
    spec_path = parse_args()
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)

    char_dir = os.path.dirname(os.path.abspath(spec_path))
    slug = os.path.basename(char_dir)
    out_3d_dir = os.path.join(char_dir, "3d")
    os.makedirs(out_3d_dir, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Extract palette & traits from character JSON
    skin_hex = spec.get("skin", {}).get("hex_base", "#C49A7A")
    hair_hex = spec.get("hair", {}).get("color_hex", "#181412")
    brow_hex = spec.get("face", {}).get("brows", {}).get("color_hex", "#1B1614")
    eye_hex = spec.get("face", {}).get("eyes", {}).get("color_hex", "#2A1F1A")
    layers = spec.get("clothing", {}).get("layers", [])
    top_hex = next((l.get("color_hex") for l in layers if l.get("slot") == "top"), "#A6A8AB")
    bot_hex = next((l.get("color_hex") for l in layers if l.get("slot") == "bottom"), "#1A1B1E")
    shoe_hex = spec.get("footwear", {}).get("color_hex", "#2B2D30")
    height_m = float(spec.get("identity", {}).get("height_cm", 182)) / 100.0
    s = height_m / 1.82

    marks_text = " ".join(spec.get("skin", {}).get("marks", [])).lower()
    has_right_tattoo = "tattoo" in marks_text and "right" in marks_text
    acc_list = spec.get("accessories", [])
    has_headphones = any("headphone" in a.get("item", "").lower() for a in acc_list)
    has_backpack = any("backpack" in a.get("item", "").lower() for a in acc_list)

    # Create authentic matte PS2 materials
    mat_skin = make_ps2_material("PS2_Skin", skin_hex)
    mat_tattoo = make_ps2_material("PS2_Skin_TattooSleeve", skin_hex, tattoo=True, skin_hex=skin_hex)
    mat_hair = make_ps2_material("PS2_HairChunk", hair_hex, roughness=0.88)
    mat_brow = make_ps2_material("PS2_FacialHair", brow_hex, roughness=0.95)
    mat_eye = make_ps2_material("PS2_Eyes", eye_hex, roughness=0.35)
    mat_top = make_ps2_material("PS2_TopGarment", top_hex, roughness=0.94)
    mat_bot = make_ps2_material("PS2_BottomGarment", bot_hex, roughness=0.93)
    mat_shoe = make_ps2_material("PS2_Footwear", shoe_hex, roughness=0.90)
    mat_sole = make_ps2_material("PS2_ShoeSole", "#4B4E54", roughness=0.95)
    mat_hp = make_ps2_material("PS2_Headphones", "#141416", roughness=0.78)
    mat_bag = make_ps2_material("PS2_Backpack", "#19191C", roughness=0.92)

    parts = []

    # 1. Torso (muscular V-tapered PS2 compression tee)
    parts.append(add_cone("Torso_UpperChest", 0.165 * s, 0.215 * s, 0.30 * s, (0, 0, 1.33 * s), scale=(1.12, 0.68, 1.0), verts=8, mat=mat_top))
    parts.append(add_cone("Torso_Waist", 0.145 * s, 0.165 * s, 0.22 * s, (0, 0, 1.09 * s), scale=(1.05, 0.66, 1.0), verts=8, mat=mat_top))
    parts.append(add_cylinder("Pelvis_ShortsBase", 0.155 * s, 0.16 * s, (0, 0, 0.94 * s), scale=(1.08, 0.72, 1.0), verts=8, mat=mat_bot))

    # 2. Neck & Angular Low-Poly Head
    parts.append(add_cylinder("Neck", 0.062 * s, 0.12 * s, (0, 0, 1.52 * s), verts=8, mat=mat_skin))
    parts.append(add_ico("Head_Cranium", 0.118 * s, (0, 0, 1.68 * s), scale=(0.88, 0.96, 1.12), subdiv=2, mat=mat_skin))
    parts.append(add_cube("Head_Jaw", 0.115 * s, (0, -0.025 * s, 1.615 * s), scale=(0.95, 0.92, 0.72), mat=mat_skin))
    parts.append(add_cone("Face_NoseWedge", 0.022 * s, 0.008 * s, 0.048 * s, (0, -0.118 * s, 1.672 * s), rot=(math.radians(78), 0, 0), verts=4, mat=mat_skin))

    # Eyes, thick brows, thin mustache & chin goatee
    for sx in (-1.0, 1.0):
        parts.append(add_cube(f"Eye_{'R' if sx < 0 else 'L'}", 0.024 * s, (sx * 0.036 * s, -0.104 * s, 1.692 * s), scale=(1.2, 0.4, 0.55), mat=mat_eye))
        parts.append(add_cube(f"Brow_{'R' if sx < 0 else 'L'}", 0.034 * s, (sx * 0.038 * s, -0.108 * s, 1.714 * s), rot=(0, 0, sx * -0.08), scale=(1.3, 0.38, 0.32), mat=mat_brow))
        parts.append(add_cube(f"Ear_{'R' if sx < 0 else 'L'}", 0.028 * s, (sx * 0.102 * s, 0.005 * s, 1.675 * s), scale=(0.45, 0.8, 1.35), mat=mat_skin))

    parts.append(add_cube("Face_Mustache", 0.044 * s, (0, -0.106 * s, 1.638 * s), scale=(1.35, 0.25, 0.22), mat=mat_brow))
    parts.append(add_cube("Face_Goatee", 0.028 * s, (0, -0.098 * s, 1.592 * s), scale=(1.0, 0.35, 0.65), mat=mat_brow))

    # 3. Solid Sculpted Center-Parted Curtains Hair Chunk
    parts.append(add_ico("Hair_Cap", 0.128 * s, (0, 0.012 * s, 1.722 * s), scale=(0.94, 1.02, 0.88), subdiv=2, mat=mat_hair))
    for sx in (-1.0, 1.0):
        parts.append(add_cube(
            f"Hair_Curtain_{'R' if sx < 0 else 'L'}",
            0.085 * s,
            (sx * 0.068 * s, -0.068 * s, 1.725 * s),
            rot=(math.radians(14), math.radians(sx * 18), math.radians(sx * -12)),
            scale=(0.82, 0.72, 1.35),
            mat=mat_hair,
        ))
        parts.append(add_cube(
            f"Hair_TempleSide_{'R' if sx < 0 else 'L'}",
            0.075 * s,
            (sx * 0.098 * s, 0.018 * s, 1.715 * s),
            scale=(0.45, 1.15, 1.15),
            mat=mat_hair,
        ))

    # 4. Arms (short sleeves + muscular angular biceps/forearms + right-arm tattoo sleeve + chunky PS2 hands)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        arm_mat = mat_tattoo if (side == "R" and has_right_tattoo) else mat_skin
        # Deltoid / Short Sleeve
        parts.append(add_ico(f"Shoulder_{side}", 0.082 * s, (sx * 0.235 * s, 0, 1.42 * s), scale=(1.05, 0.95, 1.1), subdiv=1, mat=mat_top))
        parts.append(add_cone(f"Sleeve_{side}", 0.064 * s, 0.076 * s, 0.15 * s, (sx * 0.258 * s, 0, 1.335 * s), rot=(0, math.radians(sx * -11), 0), verts=8, mat=mat_top))
        # Exposed Bicep & Forearm
        parts.append(add_cone(f"Bicep_{side}", 0.056 * s, 0.064 * s, 0.18 * s, (sx * 0.285 * s, 0, 1.21 * s), rot=(0, math.radians(sx * -11), 0), verts=8, mat=arm_mat))
        parts.append(add_cone(f"Forearm_{side}", 0.042 * s, 0.055 * s, 0.27 * s, (sx * 0.322 * s, -0.012 * s, 1.01 * s), rot=(math.radians(5), math.radians(sx * -8), 0), verts=8, mat=arm_mat))
        # Chunky PS2 Mitten Hand
        parts.append(add_cube(f"Hand_{side}", 0.072 * s, (sx * 0.345 * s, -0.022 * s, 0.835 * s), rot=(0, math.radians(sx * -6), 0), scale=(0.55, 0.95, 1.45), mat=mat_skin))

    # 5. Legs (above-knee black athletic shorts + athletic calves + chunky PS2 cross-trainers)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        parts.append(add_cone(f"ShortsLeg_{side}", 0.094 * s, 0.105 * s, 0.36 * s, (sx * 0.112 * s, 0, 0.74 * s), verts=8, mat=mat_bot))
        parts.append(add_cone(f"KneeLowerThigh_{side}", 0.068 * s, 0.078 * s, 0.14 * s, (sx * 0.112 * s, 0, 0.52 * s), verts=8, mat=mat_skin))
        parts.append(add_cone(f"Calf_{side}", 0.048 * s, 0.072 * s, 0.36 * s, (sx * 0.112 * s, 0.006 * s, 0.29 * s), verts=8, mat=mat_skin))
        # Chunky cross-trainers
        parts.append(add_cube(f"ShoeUpper_{side}", 0.11 * s, (sx * 0.112 * s, -0.042 * s, 0.072 * s), scale=(0.95, 2.05, 0.78), mat=mat_shoe))
        parts.append(add_cube(f"ShoeSole_{side}", 0.115 * s, (sx * 0.112 * s, -0.044 * s, 0.022 * s), scale=(1.02, 2.15, 0.36), mat=mat_sole))

    # 6. Signature Accessories (Headphones around neck + Gym Backpack slung over right shoulder)
    if has_headphones:
        # Neckband arc + two chunky earcups resting on collarbones
        parts.append(add_cylinder("Headphones_Band", 0.095 * s, 0.028 * s, (0, 0.015 * s, 1.485 * s), rot=(math.radians(14), 0, 0), scale=(1.05, 1.05, 1.0), verts=10, mat=mat_hp))
        for sx in (-1.0, 1.0):
            parts.append(add_cylinder(
                f"Headphones_Cup_{'R' if sx < 0 else 'L'}",
                0.048 * s,
                0.036 * s,
                (sx * 0.088 * s, -0.082 * s, 1.468 * s),
                rot=(math.radians(78), math.radians(sx * -22), 0),
                verts=10,
                mat=mat_hp,
            ))

    if has_backpack:
        # Chunky low-poly gym backpack on upper back + thick strap over right shoulder (sx = -1)
        parts.append(add_cube("Backpack_Body", 0.28 * s, (-0.02 * s, 0.185 * s, 1.24 * s), scale=(0.98, 0.56, 1.38), mat=mat_bag))
        parts.append(add_cube("Backpack_Strap_Front", 0.045 * s, (-0.155 * s, -0.105 * s, 1.29 * s), rot=(math.radians(8), math.radians(12), 0), scale=(1.0, 0.35, 6.2), mat=mat_bag))
        parts.append(add_cube("Backpack_Strap_Top", 0.048 * s, (-0.165 * s, 0.01 * s, 1.475 * s), scale=(1.0, 3.8, 0.35), mat=mat_bag))

    # Join all body parts into one unified PS2 mesh object and parent to rig
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    char_mesh = bpy.context.active_object
    char_mesh.name = f"PS2_{slug}"

    arm_obj = build_armature(s)
    char_mesh.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    blend_out = os.path.join(out_3d_dir, f"{slug}.blend")
    glb_out = os.path.join(out_3d_dir, f"{slug}.glb")

    bpy.ops.wm.save_as_mainfile(filepath=blend_out)
    bpy.ops.export_scene.gltf(filepath=glb_out, export_format="GLB")
    print(f"[PS2 3D BUILDER] Saved Blend: {blend_out}")
    print(f"[PS2 3D BUILDER] Saved GLB:   {glb_out}")


if __name__ == "__main__":
    main()
