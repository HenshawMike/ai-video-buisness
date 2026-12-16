#!/usr/bin/env python3
"""Render a 10-second PS2-era 3D corridor cutscene of MV-01 Marco Vega with synced voice & SFX."""
import math
import os
import subprocess
import wave
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
TCE_ROOT = os.path.dirname(CORE_DIR)
CHAR_DIR = os.path.join(TCE_ROOT, "marco_vega")
PICS_DIR = os.path.join(CHAR_DIR, "pics")
MEDIA_DIR = os.path.join(CHAR_DIR, "media")
SHEET_PATH = os.path.join(PICS_DIR, "marco_vega_character_sheet.jpg")
VOICE_WAV = os.path.join(MEDIA_DIR, "marco_voice.wav")
MIXED_WAV = os.path.join(MEDIA_DIR, "marco_mixed.wav")
OUT_MP4 = os.path.join(MEDIA_DIR, "marco_vega_ps2_10s.mp4")

W, H = 1280, 720
FPS = 30
DURATION = 10.0
N_FRAMES = int(FPS * DURATION)
VOICE_START = 2.8
DIALOGUE = "Look, man... I was just trying to finish my set. Now I gotta deal with this?"


def load_font(size):
    candidates = [
        "/usr/share/fonts/Adwaita/AdwaitaMono-Bold.ttf",
        "/usr/share/fonts/TTF/MesloLGS-NF-Bold.ttf",
        "/usr/share/fonts/TTF/Hack-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size=size)


def find_figure_columns(sheet_rgb):
    """Find exact (x0, x1) bounds for each of the 4 figures by detecting empty grey gaps."""
    arr = np.array(sheet_rgb, dtype=np.int16)
    bg = np.median(np.vstack([arr[0, :, :], arr[-1, :, :]]), axis=0)
    # Ignore bottom 12% shadow when detecting figure x-spans
    fg_mask = np.max(np.abs(arr[: int(arr.shape[0] * 0.88), :, :] - bg[None, None, :]), axis=2) > 12
    col_has_fg = np.any(fg_mask, axis=0)
    spans = []
    in_span = False
    start = 0
    for x, val in enumerate(col_has_fg):
        if val and not in_span:
            start = x
            in_span = True
        elif not val and in_span:
            if x - start > 40:
                spans.append((max(0, start - 6), min(arr.shape[1], x + 6)))
            in_span = False
    if in_span and arr.shape[1] - start > 40:
        spans.append((max(0, start - 6), arr.shape[1]))
    return spans


def extract_sprite(sheet_rgb, x0, x1):
    """Extract a single character view from the sheet using tight border flood-fill keying."""
    crop = sheet_rgb.crop((x0, 0, x1, sheet_rgb.height))
    arr = np.array(crop, dtype=np.int16)
    h, w, _ = arr.shape

    bg = np.median(
        np.vstack([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]]),
        axis=0,
    )

    dist = np.max(np.abs(arr - bg[None, None, :]), axis=2)
    # Tight threshold keeps light-grey compression shirt 100% solid
    is_bg_cand = dist <= 8
    # Only relax slightly in the bottom 9% for the flat floor blob shadow
    shadow_band = int(h * 0.91)
    sat = np.max(arr, axis=2) - np.min(arr, axis=2)
    lum = np.mean(arr, axis=2)
    is_shadow_cand = (sat <= 10) & (lum >= 92) & (lum <= 142)
    is_bg_cand[shadow_band:, :] |= is_shadow_cand[shadow_band:, :]

    visited = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if is_bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if is_bg_cand[y, x] and not visited[y, x]:
                visited[y, x] = True
                q.append((y, x))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(visited, 0, 255).astype(np.uint8)
    # Trim tight bounding box around non-transparent character
    ys, xs = np.where(alpha > 0)
    y_min, y_max = max(0, ys.min() - 2), min(h, ys.max() + 2)
    x_min, x_max = max(0, xs.min() - 2), min(w, xs.max() + 2)

    rgba = np.dstack([arr[y_min:y_max, x_min:x_max].astype(np.uint8), alpha[y_min:y_max, x_min:x_max]])
    img = Image.fromarray(rgba, mode="RGBA")
    return img


def find_mouth_pos(front_rgba):
    """Return (mx, my) of Marco's mouth on the front sprite."""
    w, h = front_rgba.size
    return int(w * 0.506), int(h * 0.128)


def make_mouth_variant(front_rgba, openness):
    """Apply classic PS2 3-state mouth-flap texture swap (0=closed, 1=mid, 2=wide)."""
    if openness == 0:
        return front_rgba
    im = front_rgba.copy()
    draw = ImageDraw.Draw(im)
    mx, my = find_mouth_pos(im)
    w, h = im.size
    mw = max(3, int(w * 0.022))
    mh = max(2, int(h * (0.006 if openness == 1 else 0.012)))
    draw.rectangle([mx - mw, my - mh // 2, mx + mw, my + mh], fill=(34, 18, 16, 255))
    draw.line([mx - mw + 1, my - mh // 2, mx + mw - 1, my - mh // 2], fill=(215, 200, 190, 210), width=1)
    draw.line([mx - mw + 1, my + mh + 1, mx + mw - 1, my + mh + 1], fill=(165, 112, 88, 255), width=2)
    return im


def build_audio_and_envelope():
    """Mix ambient elevator hum, footsteps, ding, and TTS voice; return per-frame lip-sync envelope."""
    sr = 24000
    n_samples = int(sr * DURATION)
    t = np.arange(n_samples) / sr

    # 1. Low-fi PS2 ambient elevator hum + soft night air
    rng = np.random.default_rng(42)
    hum = (
        0.045 * np.sin(2 * np.pi * 60 * t)
        + 0.025 * np.sin(2 * np.pi * 120 * t)
        + 0.012 * np.sin(2 * np.pi * 180 * t)
    )
    # Soft filtered room air
    noise = rng.normal(0, 1, n_samples)
    kernel = np.ones(40) / 40.0
    air = np.convolve(noise, kernel, mode="same") * 0.035

    mix = hum + air

    # 2. Subtle warm elevator chime ("ding") at t=0.25s
    ding_start = int(0.25 * sr)
    ding_len = int(1.2 * sr)
    dt = np.arange(ding_len) / sr
    ding = (
        0.14 * np.sin(2 * np.pi * 880 * dt) + 0.06 * np.sin(2 * np.pi * 1760 * dt)
    ) * np.exp(-dt * 4.2)
    mix[ding_start : ding_start + ding_len] += ding

    # 3. Four muffled sneaker footsteps on concrete during walk [0.55, 1.15, 1.75, 2.35]
    for step_t in (0.55, 1.15, 1.75, 2.35):
        s0 = int(step_t * sr)
        slen = int(0.14 * sr)
        st = np.arange(slen) / sr
        thump = 0.22 * np.sin(2 * np.pi * (95 - 40 * st / 0.14) * st) * np.exp(-st * 28)
        scuff = np.convolve(rng.normal(0, 1, slen), np.ones(12) / 12.0, mode="same") * 0.10 * np.exp(-st * 22)
        mix[s0 : s0 + slen] += thump + scuff

    # 4. Load real TTS voice line and place at VOICE_START
    with wave.open(VOICE_WAV, "rb") as w:
        assert w.getframerate() == sr
        raw = w.readframes(w.getnframes())
    voice = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    # Normalize voice cleanly
    peak = np.max(np.abs(voice)) + 1e-6
    voice = voice / peak * 0.85

    # Subtle corridor slapback echo (45ms, low level)
    delay = int(0.045 * sr)
    voice_fx = voice.copy()
    if len(voice_fx) > delay:
        voice_fx[delay:] += 0.14 * voice[:-delay]

    v0 = int(VOICE_START * sr)
    v1 = min(n_samples, v0 + len(voice_fx))
    mix[v0:v1] += voice_fx[: v1 - v0]

    # Compute per-frame lip-sync envelope strictly from the voice track
    voice_full = np.zeros(n_samples, dtype=np.float32)
    voice_full[v0:v1] = voice[: v1 - v0]
    env = []
    spf = sr // FPS
    for f in range(N_FRAMES):
        chunk = voice_full[f * spf : (f + 1) * spf]
        rms = float(np.sqrt(np.mean(chunk * chunk)))
        if rms > 0.16:
            env.append(2)
        elif rms > 0.045:
            env.append(1)
        else:
            env.append(0)

    # Save mixed stereo WAV
    mix = np.clip(mix, -0.95, 0.95)
    pcm = (mix * 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm]).ravel()
    with wave.open(MIXED_WAV, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(stereo.tobytes())

    return env, len(voice) / sr


# ---------- Simple 3D software projector for PS2 corridor ----------
def project_pt(pt, cam_pos, yaw, pitch, focal=760.0):
    x, y, z = pt[0] - cam_pos[0], pt[1] - cam_pos[1], pt[2] - cam_pos[2]
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    # Rotate around Y (yaw)
    rx = x * cy - z * sy
    rz = x * sy + z * cy
    # Rotate around X (pitch)
    ry = y * cp - rz * sp
    rz2 = y * sp + rz * cp
    if rz2 <= 0.15:
        return None
    sx = W * 0.5 + (rx / rz2) * focal
    sy_px = H * 0.5 - (ry / rz2) * focal
    return (sx, sy_px, rz2)


def fog_blend(rgb, depth, fog_rgb=(22, 20, 28), near=3.5, far=16.5):
    f = max(0.0, min(1.0, (depth - near) / (far - near)))
    return tuple(int(rgb[i] * (1 - f) + fog_rgb[i] * f) for i in range(3))


def draw_poly3d(draw, pts3d, color, cam_pos, yaw, pitch, outline=None):
    proj = [project_pt(p, cam_pos, yaw, pitch) for p in pts3d]
    if any(p is None for p in proj):
        return
    avg_z = sum(p[2] for p in proj) / len(proj)
    col = fog_blend(color, avg_z)
    out = fog_blend(outline, avg_z) if outline else None
    poly2d = [(p[0], p[1]) for p in proj]
    draw.polygon(poly2d, fill=col, outline=out)


def render_3d_room(img, cam_pos, yaw, pitch, t):
    draw = ImageDraw.Draw(img)
    # Background night fog
    draw.rectangle([0, 0, W, H], fill=(22, 20, 28))

    # Ambient fluorescent pulse
    pulse = 0.94 + 0.06 * math.sin(t * 7.5)

    # 1. Floor tiles (z from 1 to 12, x from -4 to 4)
    for zi in range(11, 0, -1):
        for xi in range(-4, 4):
            c = (52, 50, 56) if (xi + zi) % 2 == 0 else (44, 42, 48)
            # Warm amber light spill near the elevator back wall (z >= 8)
            if zi >= 8 and -2 <= xi <= 1:
                spill = (zi - 7) / 4.0 * 0.45 * pulse
                c = (
                    min(255, int(c[0] + 120 * spill)),
                    min(255, int(c[1] + 68 * spill)),
                    min(255, int(c[2] + 15 * spill)),
                )
            pts = [(xi, 0, zi), (xi + 1, 0, zi), (xi + 1, 0, zi + 1), (xi, 0, zi + 1)]
            draw_poly3d(draw, pts, c, cam_pos, yaw, pitch, outline=(30, 28, 34))

    # 2. Ceiling
    for zi in range(11, 0, -1):
        pts = [(-4, 3.6, zi), (4, 3.6, zi), (4, 3.6, zi + 1), (-4, 3.6, zi + 1)]
        draw_poly3d(draw, pts, (34, 33, 40), cam_pos, yaw, pitch, outline=(24, 24, 30))

    # Overhead recessed fluorescent light fixture
    light_col = (int(235 * pulse), int(225 * pulse), int(195 * pulse))
    draw_poly3d(draw, [(-0.6, 3.58, 4.5), (0.6, 3.58, 4.5), (0.6, 3.58, 7.2), (-0.6, 3.58, 7.2)],
                light_col, cam_pos, yaw, pitch)

    # 3. Left & Right Walls with industrial trim band
    for zi in range(11, 0, -1):
        # Left wall
        draw_poly3d(draw, [(-4, 0, zi), (-4, 0, zi + 1), (-4, 3.6, zi + 1), (-4, 3.6, zi)],
                    (58, 56, 64), cam_pos, yaw, pitch, outline=(36, 35, 42))
        draw_poly3d(draw, [(-3.98, 1.1, zi), (-3.98, 1.1, zi + 1), (-3.98, 1.35, zi + 1), (-3.98, 1.35, zi)],
                    (125, 86, 40), cam_pos, yaw, pitch)
        # Right wall
        draw_poly3d(draw, [(4, 0, zi), (4, 0, zi + 1), (4, 3.6, zi + 1), (4, 3.6, zi)],
                    (52, 50, 58), cam_pos, yaw, pitch, outline=(34, 33, 40))
        draw_poly3d(draw, [(3.98, 1.1, zi), (3.98, 1.1, zi + 1), (3.98, 1.35, zi + 1), (3.98, 1.35, zi)],
                    (118, 80, 38), cam_pos, yaw, pitch)

    # 4. Back Wall: Warm Amber Elevator Panels + Brushed Steel Doors (z = 11.5)
    z_back = 11.5
    amber_l = (int(208 * pulse), int(132 * pulse), int(38 * pulse))
    amber_r = (int(196 * pulse), int(124 * pulse), int(34 * pulse))
    draw_poly3d(draw, [(-4, 0, z_back), (-1.45, 0, z_back), (-1.45, 3.6, z_back), (-4, 3.6, z_back)],
                amber_l, cam_pos, yaw, pitch, outline=(95, 58, 20))
    draw_poly3d(draw, [(1.45, 0, z_back), (4, 0, z_back), (4, 3.6, z_back), (1.45, 3.6, z_back)],
                amber_r, cam_pos, yaw, pitch, outline=(95, 58, 20))
    # Header above elevator
    draw_poly3d(draw, [(-1.45, 2.75, z_back), (1.45, 2.75, z_back), (1.45, 3.6, z_back), (-1.45, 3.6, z_back)],
                (70, 68, 74), cam_pos, yaw, pitch, outline=(30, 30, 34))
    # Brushed steel elevator double doors
    draw_poly3d(draw, [(-1.25, 0, z_back - 0.05), (-0.03, 0, z_back - 0.05), (-0.03, 2.7, z_back - 0.05), (-1.25, 2.7, z_back - 0.05)],
                (92, 96, 102), cam_pos, yaw, pitch, outline=(36, 38, 42))
    draw_poly3d(draw, [(0.03, 0, z_back - 0.05), (1.25, 0, z_back - 0.05), (1.25, 2.7, z_back - 0.05), (0.03, 2.7, z_back - 0.05)],
                (86, 90, 96), cam_pos, yaw, pitch, outline=(36, 38, 42))
    # Amber floor indicator display above doors
    draw_poly3d(draw, [(-0.35, 2.95, z_back - 0.06), (0.35, 2.95, z_back - 0.06), (0.35, 3.22, z_back - 0.06), (-0.35, 3.22, z_back - 0.06)],
                (26, 22, 20), cam_pos, yaw, pitch, outline=(120, 120, 125))
    draw_poly3d(draw, [(-0.14, 3.03, z_back - 0.07), (0.14, 3.03, z_back - 0.07), (0.14, 3.15, z_back - 0.07), (-0.14, 3.15, z_back - 0.07)],
                (255, 165, 45), cam_pos, yaw, pitch)


def draw_ps2_hud_and_dialogue(img, t, voice_dur, font_sm, font_md):
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # Top-left PS2 Health Bar HUD
    d.rectangle([28, 24, 300, 86], fill=(14, 18, 28, 175), outline=(170, 185, 205, 220), width=2)
    d.text((40, 31), "MV-01 MARCO VEGA", fill=(235, 238, 245, 255), font=font_sm)
    # Segmented health bar
    d.rectangle([40, 56, 284, 74], fill=(28, 32, 42, 230), outline=(120, 130, 150, 220), width=1)
    for seg in range(12):
        sx0 = 43 + seg * 20
        d.rectangle([sx0, 59, sx0 + 16, 71], fill=(78, 205, 112, 245))

    # Top-right subtle PS2 tape / mode stamp
    d.rectangle([W - 196, 24, W - 28, 56], fill=(14, 18, 28, 155), outline=(140, 150, 170, 190), width=1)
    d.text((W - 184, 32), "480i  30 FPS", fill=(215, 180, 95, 235), font=font_sm)

    # Bottom PS2 Bordered Dialogue Box during [2.65s .. 9.6s]
    if 2.65 <= t <= 9.65:
        bx0, by0, bx1, by1 = 110, H - 156, W - 110, H - 28
        d.rectangle([bx0, by0, bx1, by1], fill=(12, 16, 26, 205), outline=(205, 212, 225, 240), width=3)
        d.rectangle([bx0 + 4, by0 + 4, bx1 - 4, by1 - 4], outline=(85, 105, 135, 180), width=1)
        # Nameplate tab
        d.rectangle([bx0 + 18, by0 - 28, bx0 + 210, by0 + 2], fill=(26, 36, 56, 235), outline=(205, 212, 225, 240), width=2)
        d.text((bx0 + 30, by0 - 22), "MARCO VEGA", fill=(245, 200, 95, 255), font=font_sm)

        # Typewriter progress synced to voice duration
        prog = max(0.0, min(1.0, (t - VOICE_START) / max(0.1, voice_dur - 0.25)))
        shown = DIALOGUE[: int(len(DIALOGUE) * prog)]
        # Wrap into 2 lines cleanly
        line1 = shown[:48]
        line2 = shown[48:].lstrip()
        d.text((bx0 + 26, by0 + 22), line1, fill=(242, 245, 250, 255), font=font_md)
        if line2:
            d.text((bx0 + 26, by0 + 60), line2, fill=(242, 245, 250, 255), font=font_md)

        # Blinking [X] CONTINUE prompt after speech ends
        if t >= VOICE_START + voice_dur and int(t * 2.5) % 2 == 0:
            d.text((bx1 - 190, by1 - 30), "[X] CONTINUE", fill=(120, 205, 255, 245), font=font_sm)

    img.alpha_composite(overlay)


def apply_crt_ps2_look(rgb_img):
    """Apply subtle 480i CRT scanlines and slight retro softness."""
    arr = np.array(rgb_img, dtype=np.float32)
    # Subtle scanlines every 2 pixels
    arr[1::2, :, :] *= 0.88
    # Subtle vignette
    yy, xx = np.ogrid[:H, :W]
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - H * 0.5) / (H * 0.5)
    vig = np.clip(1.0 - 0.22 * (nx * nx + ny * ny), 0.72, 1.0)
    arr *= vig[:, :, None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def main():
    os.makedirs(PICS_DIR, exist_ok=True)
    os.makedirs(MEDIA_DIR, exist_ok=True)
    sheet = Image.open(SHEET_PATH).convert("RGB")
    spans = find_figure_columns(sheet)
    print("Detected figure spans:", spans)
    front_sprite = extract_sprite(sheet, spans[0][0], spans[0][1])
    tq_sprite = extract_sprite(sheet, spans[1][0], spans[1][1])

    mouth_variants = [make_mouth_variant(front_sprite, i) for i in (0, 1, 2)]

    print("Building mixed audio & lip-sync envelope...")
    env, voice_dur = build_audio_and_envelope()
    print(f"Voice duration: {voice_dur:.2f}s, frames: {N_FRAMES}")

    font_sm = load_font(17)
    font_md = load_font(25)

    # Launch ffmpeg pipe to encode frames directly to MP4 with our mixed WAV
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}",
        "-r", str(FPS),
        "-i", "-",
        "-i", MIXED_WAV,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "19",
        "-preset", "medium",
        "-c:a", "aac",
        "-b:a", "160k",
        "-shortest",
        OUT_MP4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    sample_frames = {0: "frame_0s.jpg", 45: "frame_1.5s.jpg", 135: "frame_4.5s.jpg", 255: "frame_8.5s.jpg"}

    for f in range(N_FRAMES):
        t = f / FPS

        # Camera choreography: gentle PS2 third-person orbit + push-in
        if t < 2.8:
            p = t / 2.8
            cam_x = -0.85 * (1.0 - p)
            cam_y = 1.55 - 0.08 * p
            cam_z = 1.1 + 0.75 * p
            yaw = 0.14 * (1.0 - p)
            pitch = -0.02
        else:
            p = (t - 2.8) / (DURATION - 2.8)
            cam_x = 0.22 * math.sin(p * math.pi * 0.85)
            cam_y = 1.47 + 0.03 * math.sin(t * 1.4)
            cam_z = 1.85 + 0.65 * p
            yaw = -0.045 * math.sin(p * math.pi * 0.85)
            pitch = -0.015

        # Marco Vega 3D world motion:
        # [0..2.6s] walks forward from z=7.4 -> z=5.1 with slight stiff PS2 bob
        if t < 2.6:
            wp = t / 2.6
            marco_z = 7.4 - 2.3 * wp
            marco_x = -0.35 * (1.0 - wp)
            bob = abs(math.sin(t * math.pi * 1.65)) * 0.055
            sway_x = math.sin(t * math.pi * 1.65) * 0.025
            sprite = tq_sprite if t < 1.95 else front_sprite
        else:
            marco_z = 5.1
            marco_x = 0.0
            # Stiff PS2 idle breathing sway
            bob = 0.012 * math.sin(t * 2.6)
            sway_x = 0.008 * math.sin(t * 1.3)
            sprite = mouth_variants[env[f]]

        # 1. Render 3D PS2 corridor
        frame = Image.new("RGBA", (W, H), (22, 20, 28, 255))
        render_3d_room(frame, (cam_x, cam_y, cam_z), yaw, pitch, t)

        # 2. Project Marco's feet & head into 2D screen space
        feet_p = project_pt((marco_x + sway_x, 0.0 + bob, marco_z), (cam_x, cam_y, cam_z), yaw, pitch)
        head_p = project_pt((marco_x + sway_x, 1.82 + bob, marco_z), (cam_x, cam_y, cam_z), yaw, pitch)
        shadow_p = project_pt((marco_x + sway_x, 0.0, marco_z), (cam_x, cam_y, cam_z), yaw, pitch)

        if feet_p and head_p and shadow_p:
            # Draw PS2 dark blob shadow on floor
            sh_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sh_layer)
            char_h = max(40, int(feet_p[1] - head_p[1]))
            sw = int(char_h * 0.24)
            sh = max(8, int(char_h * 0.055))
            sx, sy = int(shadow_p[0]), int(shadow_p[1])
            sd.ellipse([sx - sw, sy - sh, sx + sw, sy + sh], fill=(10, 10, 14, 155))
            frame.alpha_composite(sh_layer)

            # Scale and composite Marco sprite with subtle bilinear PS2 feel
            aspect = sprite.width / sprite.height
            char_w = max(20, int(char_h * aspect))
            resized = sprite.resize((char_w, char_h), Image.Resampling.BILINEAR)
            px = int(feet_p[0] - char_w * 0.5)
            py = int(feet_p[1] - char_h)
            frame.alpha_composite(resized, (px, py))

        # 3. PS2 HUD & Dialogue Box
        draw_ps2_hud_and_dialogue(frame, t, voice_dur, font_sm, font_md)

        # 4. Subtle 480i CRT finish
        rgb = apply_crt_ps2_look(frame.convert("RGB"))

        if f in sample_frames:
            rgb.save(os.path.join(PICS_DIR, sample_frames[f]), quality=92)

        proc.stdin.write(rgb.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with code {ret}")
    print("DONE! Saved:", OUT_MP4)


if __name__ == "__main__":
    main()
