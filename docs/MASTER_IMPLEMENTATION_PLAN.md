# Master Implementation Plan — Margin of Safety Agent

## 1. Product & Creative Identity
- **Channel:** Margin of Safety (*Every failure rewrites the blueprint.*)
- **Formats:** One 60–75s YouTube Short daily; one 8–12m documentary weekly (introduced after Short pipeline stabilizes).
- **Aesthetic:** Dark technical drafting-table, blueprint-style animated schematics (cyan = normal operation, red = failure point), calm analytical narration, no face-cam, no generic AI slideshows.
- **Cost Constraint:** ₹0 target production cost using local processing and open-source tools.

## 2. Pipeline & Module Responsibilities

```
Daily Scheduler (LaunchAgent, Asia/Kolkata)
  -> Topic Research (research/)
  -> Primary Source Verification (sources/)
  -> Topic Selection & Deduplication (topics/, editorial/)
  -> Script Generation (scripting/)
  -> Scene Planning (storyboard/)
  -> Voiceover (Piper TTS) + OpenMontage Production (production/)
  -> Video Quality Control (quality/)
  -> Human Approval Gate (storage/ + CLI)
  -> YouTube Upload (publishing/ via youtubeuploader)
  -> Scheduling & Logs (scheduler/, storage/)
```

| Module | Input | Output | Failure Behavior |
| :--- | :--- | :--- | :--- |
| `environment/` | Host OS/tools | Preflight report | Abort run with exact install command |
| `research/` | Seed domains | Candidate topics + URLs | Retry with backoff; log network error |
| `sources/` | Candidate URLs | Verified claims + licenses | Reject unverified claims |
| `topics/` | Candidate topics | Deduplicated topic queue | Skip previously processed slugs |
| `editorial/` | Verified topic | Approved editorial brief | Hold in `pending` state |
| `scripting/` | Editorial brief | Structured script | Fallback/retry LLM; never publish empty |
| `storyboard/` | Script | Blueprint scene manifest | Validate JSON schema before render |
| `production/` | Storyboard + WAV | Rendered `.mp4` | Check disk space first; capture stderr |
| `quality/` | `.mp4` | Pass/Fail QC report | Quarantine failed renders |
| `publishing/` | Approved `.mp4` + metadata | YouTube video ID | Respect `DRY_RUN` & approval gate |
| `scheduler/` | LaunchAgent plist | Triggered pipeline run | Absolute paths; `Asia/Kolkata` |
| `storage/` | Domain objects | SQLite rows | Transactional writes; error logging |
| `config/` | `.env` + env vars | Typed `Settings` | Fail fast on invalid paths |

## 3. Five-Stage Implementation Sequence
- **Stage 1 (Current):** Foundation, environment audit, architecture, SQLite schema, config, preflight.
- **Stage 2:** Research, source verification, topic deduplication, and local Ollama scripting/storyboard.
- **Stage 3:** Piper TTS voiceover + OpenMontage/Remotion blueprint production + QC.
- **Stage 4:** Human approval workflow + `youtubeuploader` integration (private/unlisted test).
- **Stage 5:** macOS `LaunchAgent` daily scheduler, failure recovery, and weekly documentary mode.
