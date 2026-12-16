# MO-02 — Marco Vega Elevator PS2+ Cutscene

**Target Character:** [MV-01 — Marco Vega](../../the_character_engine/marco_vega/README.md)  
**Environment Set:** [ENV-03 — Dark Slate Elevator Lobby](../../the_environment_asset/dark_slate_elevator_lobby/README.md)  
**Motion Tier:** `upgraded_ps2_plus` · 10.0s · `1280×720` · `30 fps` · `H.264 + AAC`

## Rendered Video
- **Final Cutscene MP4:** [marco_vega_elevator_ps2plus_10s.mp4](../../the_character_engine/marco_vega/media/marco_vega_elevator_ps2plus_10s.mp4)
- **Voice Track:** [marco_voice.wav](../../the_character_engine/marco_vega/media/marco_voice.wav) (`gemini-3.8-flash-tts`, Charon voice, 3.97s)
- **Mixed Audio:** [marco_elevator_ps2plus_mixed.wav](../../the_character_engine/marco_vega/media/marco_elevator_ps2plus_mixed.wav) (lobby hum, two-tone elevator chime, concrete footsteps, slapback-echo voice)
- **Renderer:** [render_ps2plus_cutscene.py](../core/render_ps2plus_cutscene.py)

## Preview Frames

| 1.0s — Walk-In from Elevator Doors | 4.5s — Dialogue Delivery |
| --- | --- |
| ![1.0s Walk-In](pics/frame_1s.jpg) | ![4.5s Dialogue](pics/frame_4.5s.jpg) |

| 6.0s — Punchline & Brow Furrow | 8.5s — 2-Frame PS2 Blink & Settle |
| --- | --- |
| ![6.0s Punchline](pics/frame_6s_punchline.jpg) | ![8.5s Blink](pics/frame_8.5s.jpg) |

## Files
- Source Spec: [marco_vega_elevator_cutscene.json](marco_vega_elevator_cutscene.json)
- Compiled Prompts: [marco_vega_elevator_cutscene.compiled.json](marco_vega_elevator_cutscene.compiled.json)
- Preview Frames: `pics/`

## PS2+ Upgrades Included
- **4-state audio-synced mouth-flap** driven by RMS energy of `marco_voice.wav`
- **Crisp 2-frame texture-swap blinks** timed to natural pauses (`1.85s`, `4.15s`, `6.25s`, `8.45s`)
- **Subtle annoyed brow furrow** on the punchline (`4.85s–7.05s`)
- **Audio-driven head-bob & lean-in** paired with smooth linear 2.5D camera dolly push-in across `ENV-03`
- **Cool lobby color grade + subtle green wall-screen rim spill** + grounded PS2 blob shadow + 480i CRT scanlines
