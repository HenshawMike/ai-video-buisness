# ENV-02 — Nigerian Road

**Type / Era:** Exterior Urban Highway · Racing · Mid PS2 (2003–2004)  
**Atmosphere:** Day · Clear Hazy Midday · Key Light `#E8DFC8` · Fog `#C8D0D4`  
**Rights:** Real public space reference (`reference_location.jpg`, bystanders & plates stripped) · Personal use · Blank signage

![ENV-02 Nigerian Road PS2 Establishing Shot](pics/establishing_shot.jpg)

---

## Files in This Folder
- **Source Spec:** [nigerian_road.json](nigerian_road.json)
- **Compiled Prompts:** [nigerian_road.compiled.json](nigerian_road.compiled.json)
- **Establishing Shot (Approved):** [pics/establishing_shot.jpg](pics/establishing_shot.jpg)
- **Real-Place Reference:** [pics/reference_location.jpg](pics/reference_location.jpg)

---

## Drift Checklist (Approved Establishing Shot)
- [x] Matches exact real-place spatial layout (sweeping dual-carriageway dipping into valley and climbing steep hill into pale midday fog)
- [x] Completely empty highway with zero cars, people, license plates, or HUD/UI
- [x] Asphalt (`#6E7276`), yellow shoulder line (`#C8A23C`), red-earth verge, tropical bush (`#3B5428`), and pale fog (`#C8D0D4`) match palette hexes
- [x] Black-and-white vertical-striped concrete Jersey median barrier and repeating low-res asphalt tile seams read as authentic PS2 racing era
- [x] Zero billboards, brand logos, or readable text

## Recompile Command
```bash
python3 the_environment_asset/core/ps2_env_compile.py the_environment_asset/nigerian_road/nigerian_road.json --strict-refs
```
