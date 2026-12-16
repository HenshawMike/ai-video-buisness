# THE BARISTER — Season 1 (`S1`)

Every Season 1 episode compiled with `"series_folder": "THE BARISTER"` and `"season": "S1"` in `the_script_engine/` is automatically exported here as a **100% self-contained episode folder**:

```text
S1/
└── ep_01_<slug>/
    ├── README.md                    # Episode upload packet & dynamic asset checklist
    ├── recommended_assets.json      # Dynamic Ready vs. Missing asset report
    ├── assets/                      # ALL studio assets needed for this episode (auto-bundled!)
    │   ├── characters/              # Turnaround sheets + JSONs for characters in this ep
    │   ├── environments/            # Establishing shots + JSONs for sets in this ep
    │   ├── props/                   # Hero prop sheets + JSONs for props in this ep
    │   └── motions/                 # Motion specs linked to this ep
    ├── shots/                       # shot_01.json .. shot_N.json + all_shots.json
    ├── audio/                       # voice_batch_manifest.json + generated TTS WAVs
    └── final_upload/                # Final stitched MP4 ready for TikTok / Reels / YouTube
```

*Awaiting Season 1 Episode 1!*
