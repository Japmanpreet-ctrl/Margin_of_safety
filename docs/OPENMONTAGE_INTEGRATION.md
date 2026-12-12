# OpenMontage Integration

- **Pipeline:** `animation` (diagram-led explainers, blueprint schematics).
- **Rendering Engine:** `remotion` (recommended for React-based technical schematics).
- **Composition Modes:** `templated` for daily Shorts (`9:16`), `atelier` for weekly documentaries (`16:9`).
- **Handoff Contract:** `OpenMontageAdapter` validates `approved` script status, blocks duplicates, and exports `openmontage_handoff.json` conforming to `schemas/openmontage_handoff.schema.json`.
- **Current Environment Blockers (to install outside sandbox):**
  1. `brew install ffmpeg`
  2. Install Node `22.23.4` (e.g., via `fnm install 22.23.4`)
  3. `git clone https://github.com/OpenMontageInc/OpenMontage.git ~/Projects/OpenMontage && cd ~/Projects/OpenMontage && make setup`
