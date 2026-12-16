# ENV-01 — Midnight Diner Corner

**Type / Era:** Interior · Noir · Mid PS2 (2003–2004)  
**Atmosphere:** Midnight · Light Rain · Key Light `#E09A48` · Fog `#1B222C`  
**Rights:** Fictional original design · Personal use · Blank signage (`signage_policy: "blank"`)

![ENV-01 Midnight Diner Corner PS2 Establishing Shot](pics/establishing_shot.jpg)

---

## Files in This Folder
- **Source Spec:** [midnight_diner_corner.json](midnight_diner_corner.json)
- **Compiled Prompts:** [midnight_diner_corner.compiled.json](midnight_diner_corner.compiled.json)
- **Establishing Shot (Approved):** [pics/establishing_shot.jpg](pics/establishing_shot.jpg)

---

## Drift Checklist (Approved Establishing Shot)
- [x] Reads as authentic 2003–2004 PS2 hardware (chunky facets, repeating checkered floor, baked corner grime, no modern PBR/UE5)
- [x] Completely empty set with zero stray people or HUD/UI
- [x] Wall (`#2E4C4A`), booth (`#6E2326`), key light (`#E09A48`), and night rain fog (`#1B222C`) match palette hexes
- [x] Hero props (4 octagonal stools, jukebox, neon border) and food (8-sided coffee mug, chunky burger & fries basket) read as authentic low-poly PS2
- [x] Zero real-world brand logos or garbled readable text (blank blurred-bar menu board)

## Recompile Command
```bash
python3 the_environment_asset/core/ps2_env_compile.py the_environment_asset/midnight_diner_corner/midnight_diner_corner.json
```
