# Margin of Safety Agent

**Channel:** Margin of Safety — *Every failure rewrites the blueprint.*  
**Niche:** Forensic Infrastructure & Systems Engineering  
**Target:** ₹0 local-first automated YouTube production on Apple Silicon (M4 Mac, 16 GB Unified Memory).

## Architecture Overview

`margin-of-safety-agent` is a modular Python application that separates research, editorial selection, scripting, video production, quality control, and YouTube publishing into independent layers backed by SQLite:

- `research/` & `sources/`: Primary source discovery, URL/license tracking, and claim verification.
- `topics/` & `editorial/`: Topic deduplication, failure-mechanism taxonomy, and editorial selection.
- `scripting/` & `storyboard/`: Documentary/Short script generation and blueprint-style scene planning.
- `production/`: Local TTS (Piper) and OpenMontage/Remotion video composition adapter.
- `quality/`: Automated media validation (duration, resolution, audio levels, subtitle sync).
- `publishing/`: `youtubeuploader` wrapper with explicit human-approval gates and `DRY_RUN` mode.
- `scheduler/`: macOS `LaunchAgent` integration using `Asia/Kolkata` local time and absolute paths.
- `storage/` & `config/`: SQLite persistence and `.env` configuration.

## Quickstart & Environment Diagnostic

1. Copy `.env.example` to `.env` (never commit `.env` or credential files).
2. Run the environment preflight diagnostic:
   ```bash
   ./scripts/preflight.sh
   ```
3. Run the Stage 1 foundation tests:
   ```bash
   PYTHONPATH=src python3 -m unittest discover -s tests -v
   ```

## Documentation

- [Master Implementation Plan](docs/MASTER_IMPLEMENTATION_PLAN.md)
- [Technical Decisions](docs/TECHNICAL_DECISIONS.md)
- [Acceptance Criteria](docs/ACCEPTANCE_CRITERIA.md)
- [Integration Spike](docs/INTEGRATION_SPIKE.md)
