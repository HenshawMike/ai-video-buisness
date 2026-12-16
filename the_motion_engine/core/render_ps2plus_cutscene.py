#!/usr/bin/env python3
"""Render an upgraded 10s PS2+ cutscene of MV-01 Marco Vega inside ENV-03 Dark Slate Elevator Lobby."""
import math
import os
import subprocess
import wave
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageFont

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
MOTION_ROOT = os.path.dirname(CORE_DIR)
STUDIO_ROOT = os.path.dirname(MOTION_ROOT)

SHEET_PATH = os.path.join(STUDIO_ROOT, "the_character_engine", "marco_vega", "pics", "marco_vega_character_sheet.jpg")
ENV_PLATE = os.path.join(STUDIO_ROOT, "the_environment_asset", "dark_slate_elevator_lobby", "pics", "establishing_shot.jpg")
VOICE_WAV = os.path.join(STUDIO_ROOT, "the_character_engine", "marco_vega", "media", "marco_voice.wav")
MIXED_WAV = os.path.join(STUDIO_ROOT, "the_character_engine", "marco_vega", "media", "marco_elevator_ps2plus_mixed.wav")
OUT_MP4 = os.path.join(STUDIO_ROOT, "the_character_engine", "marco_vega", "media", "marco_vega_elevator_ps2plus_10s.mp4")
PREVIEW_DIR = os.path.join(MOTION_ROOT, "marco_vega_elevator_cutscene", "pics")

W, H = 1280, 720
FPS = 30
DURATION = 10.0
N_FRAMES = int(FPS * DURATION)
VOICE_START = 2.8
DIALOGUE = "Look, man... I was just trying to finish my set. Now I gotta deal with this?"
BLINK_TIMES = (1.85, 4.15, 6.25, 8.45)


def load_font(size):
    for p in (
        "/usr/share/fonts/Adwaita/AdwaitaMono-Bold.ttf",
        "/usr/share/fonts/TTF/MesloLGS-NF-Bold.ttf",
        "/usr/share/fonts/TTF/Hack-Regular.ttf",
    ):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size=size)


def find_figure_columns(sheet_rgb):
    arr = np.array(sheet_rgb, dtype=np.int16)
    bg = np.median(np.vstack([arr[0, :, :], arr[-1, :, :]]), axis=0)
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
    crop = sheet_rgb.crop((x0, 0, x1, sheet_rgb.height))
    arr = np.array(crop, dtype=np.int16)
    h, w, _ = arr.shape
    bg = np.median(np.vstack([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]]), axis=0)
    dist = np.max(np.abs(arr - bg[None, None, :]), axis=2)
    is_bg_cand = dist <= 8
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
    ys, xs = np.where(alpha > 0)
    y0, y1 = max(0, ys.min() - 2), min(h, ys.max() + 2)
    x_min, x_max = max(0, xs.min() - 2), min(w, xs.max() + 2)
    rgba = np.dstack([arr[y0:y1, x_min:x_max].astype(np.uint8), alpha[y0:y1, x_min:x_max]])
    return Image.fromarray(rgba, mode="RGBA")


def grade_for_lobby(rgba_img):
    """Subtle cool-slate lobby lighting grade + faint green wall-screen rim on right edge."""
    arr = np.array(rgba_img, dtype=np.float32)
    # Cool lobby ambient match (slightly darker, cooler blue-slate tint)
    arr[:, :, 0] *= 0.87
    arr[:, :, 1] *= 0.90
    arr[:, :, 2] *= 0.94
    # Subtle green screen spill along the right 25% edge of the character
    w = arr.shape[1]
    ramp = np.linspace(0.0, 1.0, w)[None, :]
    rim = np.clip((ramp - 0.72) / 0.28, 0.0, 1.0)
    arr[:, :, 1] = np.clip(arr[:, :, 1] + rim * 12.0, 0, 255)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGBA")


def make_face_variant(front_rgba, mouth_state=0, blink=False, furrowed=False):
    """PS2+ 4-state mouth-flap + 2-frame texture-swap blink + subtle annoyed brow furrow."""
    if mouth_state == 0 and not blink and not furrowed:
        return front_rgba
    im = front_rgba.copy()
    d = ImageDraw.Draw(im)
    w, h = im.size

    # 1. 4-state PS2+ mouth flap (0=closed, 1=small, 2=mid, 3=wide)
    if mouth_state > 0:
        mx, my = int(w * 0.506), int(h * 0.131)
        mw = max(3, int(w * (0.014 if mouth_state == 1 else (0.018 if mouth_state == 2 else 0.022))))
        mh = max(2, int(h * (0.003 if mouth_state == 1 else (0.0055 if mouth_state == 2 else 0.0085))))
        d.ellipse([mx - mw, my - mh // 2, mx + mw, my + mh], fill=(32, 18, 17, 255))
        if mouth_state >= 2:
            d.line([mx - mw + 2, my - mh // 2 + 1, mx + mw - 2, my - mh // 2 + 1], fill=(210, 198, 190, 210), width=1)
        d.line([mx - mw + 2, my + mh + 1, mx + mw - 2, my + mh + 1], fill=(152, 104, 84, 235), width=1)

    # 2. Crisp 2-frame PS2 texture-swap eye blink
    if blink:
        ey = int(h * 0.088)
        for ex in (int(w * 0.466), int(w * 0.544)):
            ew = max(4, int(w * 0.023))
            eh = max(3, int(h * 0.006))
            d.rectangle([ex - ew, ey - eh, ex + ew, ey + eh], fill=(156, 114, 92, 255))
            d.line([ex - ew, ey + 1, ex + ew, ey + 1], fill=(38, 26, 22, 255), width=2)

    # 3. Subtle PS2+ annoyed brow furrow on punchline
    if furrowed:
        by = int(h * 0.077)
        d.line([int(w * 0.445), by - 1, int(w * 0.492), by + 2], fill=(26, 20, 18, 255), width=2)
        d.line([int(w * 0.565), by - 1, int(w * 0.518), by + 2], fill=(26, 20, 18, 255), width=2)

    return im


def build_audio_and_envelopes():
    sr = 24000
    n_samples = int(sr * DURATION)
    t = np.arange(n_samples) / sr
    rng = np.random.default_rng(77)

    # Lobby fluorescent hum + subtle AC air
    hum = 0.036 * np.sin(2 * np.pi * 60 * t) + 0.020 * np.sin(2 * np.pi * 120 * t)
    air = np.convolve(rng.normal(0, 1, n_samples), np.ones(45) / 45.0, mode="same") * 0.028
    mix = hum + air

    # Crisp two-tone elevator arrival chime at t=0.20s
    for idx, (freq, offset) in enumerate(((784.0, 0.20), (1046.5, 0.46))):
        s0 = int(offset * sr)
        slen = int(0.85 * sr)
        dt = np.arange(slen) / sr
        tone = (0.11 * np.sin(2 * np.pi * freq * dt) + 0.04 * np.sin(2 * np.pi * freq * 2 * dt)) * np.exp(-dt * 4.5)
        mix[s0 : s0 + slen] += tone

    # Four concrete footsteps during walk-in [0.65, 1.25, 1.85, 2.40]
    for step_t in (0.65, 1.25, 1.85, 2.40):
        s0 = int(step_t * sr)
        slen = int(0.14 * sr)
        st = np.arange(slen) / sr
        thump = 0.22 * np.sin(2 * np.pi * (100 - 45 * st / 0.14) * st) * np.exp(-st * 28)
        scuff = np.convolve(rng.normal(0, 1, slen), np.ones(10) / 10.0, mode="same") * 0.09 * np.exp(-st * 24)
        mix[s0 : s0 + slen] += thump + scuff

    with wave.open(VOICE_WAV, "rb") as w:
        assert w.getframerate() == sr
        raw = w.readframes(w.getnframes())
    voice = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    voice = voice / (np.max(np.abs(voice)) + 1e-6) * 0.86

    # Subtle concrete-lobby slapback echo (42ms)
    delay = int(0.042 * sr)
    voice_fx = voice.copy()
    if len(voice_fx) > delay:
        voice_fx[delay:] += 0.14 * voice[:-delay]

    v0 = int(VOICE_START * sr)
    v1 = min(n_samples, v0 + len(voice_fx))
    mix[v0:v1] += voice_fx[: v1 - v0]

    voice_full = np.zeros(n_samples, dtype=np.float32)
    voice_full[v0:v1] = voice[: v1 - v0]

    mouth_env = []
    energy_env = []
    spf = sr // FPS
    for f in range(N_FRAMES):
        chunk = voice_full[f * spf : (f + 1) * spf]
        rms = float(np.sqrt(np.mean(chunk * chunk)))
        energy_env.append(min(1.0, rms / 0.22))
        if rms > 0.19:
            mouth_env.append(3)
        elif rms > 0.10:
            mouth_env.append(2)
        elif rms > 0.038:
            mouth_env.append(1)
        else:
            mouth_env.append(0)

    mix = np.clip(mix, -0.95, 0.95)
    pcm = (mix * 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm]).ravel()
    with wave.open(MIXED_WAV, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(stereo.tobytes())

    return mouth_env, energy_env, len(voice) / sr


def render_bg_camera(env_img, t):
    """Smooth 2.5D linear PS2 cutscene dolly push-in & subtle pan across the elevator lobby plate."""
    # Start wide (1.03x), smoothly push in to 1.15x by 10s
    zoom = 1.03 + 0.12 * (t / DURATION)
    # Subtle rightward pan as Marco steps forward and faces camera
    pan_x = -0.015 * (1.0 - min(1.0, t / 3.5))
    pan_y = 0.012 * (t / DURATION)

    ew, eh = env_img.size
    crop_w = int(ew / zoom)
    crop_h = int(eh / zoom)
    cx = int(ew * (0.5 + pan_x))
    cy = int(eh * (0.5 + pan_y))
    x0 = max(0, min(ew - crop_w, cx - crop_w // 2))
    y0 = max(0, min(eh - crop_h, cy - crop_h // 2))
    bg = env_img.crop((x0, y0, x0 + crop_w, y0 + crop_h)).resize((W, H), Image.Resampling.BILINEAR)
    pulse = 0.97 + 0.03 * math.sin(t * 6.5)
    return bg, zoom, pulse


def build_static_hud(font_sm):
    """Pre-render the static top-left Health Bar & top-right PS2+ badge once."""
    hud_h = 96
    overlay = Image.new("RGBA", (W, hud_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # Top-left PS2 Health Bar HUD
    d.rectangle([28, 24, 304, 86], fill=(12, 16, 24, 185), outline=(165, 180, 200, 225), width=2)
    d.text((40, 31), "MV-01 MARCO VEGA", fill=(235, 240, 248, 255), font=font_sm)
    d.rectangle([40, 56, 286, 74], fill=(24, 28, 38, 235), outline=(115, 128, 148, 220), width=1)
    for seg in range(12):
        sx0 = 43 + seg * 20
        d.rectangle([sx0, 59, sx0 + 16, 71], fill=(78, 205, 112, 245))

    # Top-right PS2+ mode badge
    d.rectangle([W - 228, 24, W - 28, 56], fill=(12, 16, 24, 165), outline=(135, 148, 168, 200), width=1)
    d.text((W - 216, 32), "PS2+ 480i 30 FPS", fill=(120, 220, 145, 240), font=font_sm)
    return overlay


def paste_dialogue_box(rgb_frame, t, voice_dur, font_sm, font_md):
    if not (2.65 <= t <= 9.65):
        return
    bx0, by0, bx1, by1 = 110, H - 156, W - 110, H - 28
    top_pad = 30
    bw, bh = bx1 - bx0 + 2, (by1 - by0) + top_pad + 2
    box = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(box)

    oy = top_pad
    d.rectangle([0, oy, bx1 - bx0, oy + (by1 - by0)], fill=(10, 14, 22, 212), outline=(205, 214, 228, 242), width=3)
    d.rectangle([4, oy + 4, bx1 - bx0 - 4, oy + (by1 - by0) - 4], outline=(82, 102, 132, 185), width=1)
    d.rectangle([18, oy - 28, 214, oy + 2], fill=(22, 32, 48, 240), outline=(205, 214, 228, 242), width=2)
    d.text((30, oy - 22), "MARCO VEGA", fill=(245, 200, 95, 255), font=font_sm)

    prog = max(0.0, min(1.0, (t - VOICE_START) / max(0.1, voice_dur - 0.25)))
    shown = DIALOGUE[: int(len(DIALOGUE) * prog)]
    line1 = shown[:48]
    line2 = shown[48:].lstrip()
    d.text((26, oy + 22), line1, fill=(242, 246, 252, 255), font=font_md)
    if line2:
        d.text((26, oy + 60), line2, fill=(242, 246, 252, 255), font=font_md)

    if t >= VOICE_START + voice_dur and int(t * 2.5) % 2 == 0:
        d.text((bx1 - bx0 - 196, oy + (by1 - by0) - 30), "[X] CONTINUE", fill=(120, 205, 255, 245), font=font_sm)

    rgb_frame.paste(box, (bx0, by0 - top_pad), box)


def build_crt_mask():
    yy, xx = np.ogrid[:H, :W]
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - H * 0.5) / (H * 0.5)
    vig = np.clip(1.0 - 0.20 * (nx * nx + ny * ny), 0.75, 1.0).astype(np.float32)
    vig[1::2, :] *= 0.89
    return vig[:, :, None]


def apply_crt_ps2_look(rgb_img, crt_mask, pulse=1.0):
    arr = np.asarray(rgb_img, dtype=np.float32) * (crt_mask * pulse)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")


def main():
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    sheet = Image.open(SHEET_PATH).convert("RGB")
    env_img = Image.open(ENV_PLATE).convert("RGB")

    spans = find_figure_columns(sheet)
    print("Detected character spans:", spans)
    front_raw = grade_for_lobby(extract_sprite(sheet, spans[0][0], spans[0][1]))
    tq_raw = grade_for_lobby(extract_sprite(sheet, spans[1][0], spans[1][1]))

    # Pre-cache PS2+ facial states (mouth 0..3 x blink F/T x furrowed F/T)
    face_cache = {}
    for ms in (0, 1, 2, 3):
        for bl in (False, True):
            for fur in (False, True):
                face_cache[(ms, bl, fur)] = make_face_variant(front_raw, mouth_state=ms, blink=bl, furrowed=fur)

    mouth_env, energy_env, voice_dur = build_audio_and_envelopes()
    print(f"Mixed audio ready. Voice duration: {voice_dur:.2f}s")

    font_sm = load_font(17)
    font_md = load_font(25)
    static_hud = build_static_hud(font_sm)
    crt_mask = build_crt_mask()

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
        "-preset", "veryfast",
        "-c:a", "aac",
        "-b:a", "160k",
        "-shortest",
        OUT_MP4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    samples = {30: "frame_1s.jpg", 135: "frame_4.5s.jpg", 180: "frame_6s_punchline.jpg", 255: "frame_8.5s.jpg"}

    for f in range(N_FRAMES):
        t = f / FPS
        frame, zoom, pulse = render_bg_camera(env_img, t)

        # Blink check (2 frames = 0.067s crisp PS2 texture swap)
        is_blink = any(0.0 <= (t - bt) < 0.07 for bt in BLINK_TIMES)
        is_furrowed = 4.85 <= t <= 7.05

        # Marco Vega PS2+ Motion Choreography:
        # [0..2.65s] Steps forward from elevator doors (x=44% -> 48%, feet_y=79% -> 94%, height=330 -> 490)
        if t < 2.65:
            p = t / 2.65
            # Smooth ease-out step forward
            ep = 1.0 - (1.0 - p) ** 1.4
            foot_x = int(W * (0.435 + 0.045 * ep))
            foot_y = int(H * (0.785 + 0.165 * ep))
            char_h = int((345 + 150 * ep) * (zoom / 1.03))
            bob_px = int(abs(math.sin(t * math.pi * 1.65)) * 12)
            sway_px = int(math.sin(t * math.pi * 1.65) * 4)
            sprite = tq_raw if t < 2.05 else face_cache[(0, is_blink, False)]
        else:
            # PS2+ Expressive Talking & Idle Sway
            en = energy_env[f]
            # Subtle lean-in on vocal emphasis peaks + rhythmic PS2+ head/shoulder beat
            lean_scale = 1.0 + 0.022 * en
            foot_x = int(W * 0.48)
            foot_y = int(H * 0.95)
            char_h = int(495 * (zoom / 1.03) * lean_scale)
            bob_px = int(3.5 * math.sin(t * 2.7) + 4.5 * en * math.sin(t * 14.0))
            sway_px = int(3.0 * math.sin(t * 1.35) + 3.5 * en * math.cos(t * 6.5))
            sprite = face_cache[(mouth_env[f], is_blink, is_furrowed)]

        # Grounded PS2 dark blob shadow on concrete lobby floor (local crop paste)
        sw = int(char_h * 0.25)
        sh = max(10, int(char_h * 0.055))
        sh_crop = Image.new("RGBA", (sw * 2 + 2, sh * 2 + 2), (0, 0, 0, 0))
        ImageDraw.Draw(sh_crop).ellipse([0, 0, sw * 2, sh * 2], fill=(8, 10, 14, 170))
        frame.paste(sh_crop, (foot_x + sway_px - sw, foot_y - sh), sh_crop)

        # Composite Marco sprite
        aspect = sprite.width / sprite.height
        char_w = max(20, int(char_h * aspect))
        resized = sprite.resize((char_w, char_h), Image.Resampling.BILINEAR)
        px = int(foot_x + sway_px - char_w * 0.5)
        py = int(foot_y - bob_px - char_h)
        frame.paste(resized, (px, py), resized)

        # Composite HUD & Dialogue Box
        frame.paste(static_hud, (0, 0), static_hud)
        paste_dialogue_box(frame, t, voice_dur, font_sm, font_md)
        rgb = apply_crt_ps2_look(frame, crt_mask, pulse)

        if f in samples:
            rgb.save(os.path.join(PREVIEW_DIR, samples[f]), quality=92)

        proc.stdin.write(rgb.tobytes())

    proc.stdin.close()
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with code {ret}")
    print("DONE! Saved:", OUT_MP4)


if __name__ == "__main__":
    main()
