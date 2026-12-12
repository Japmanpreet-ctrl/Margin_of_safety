# Acceptance Criteria — All 5 Stages

## Stage 1: Foundation, Environment Audit & Master Architecture (Current)
- [x] Real Mac environment audited (arch, macOS, RAM, disk, brew, python, node, npm, ffmpeg, git, ollama, piper, youtubeuploader).
- [x] `scripts/preflight.sh` runs cleanly and reports exact missing dependencies + install commands.
- [x] Project skeleton created with all 13 logical modules.
- [x] `.gitignore` and `.env.example` protect all secrets, tokens, and generated media.
- [x] `Settings.load()` loads configuration with `DRY_RUN=true` and `TIMEZONE=Asia/Kolkata` by default.
- [x] SQLite schema initializes all 7 tables (`topics`, `research_sources`, `factual_claims`, `scripts`, `production_runs`, `uploads`, `error_logs`).
- [x] Stage 1 unit tests pass.

## Stage 2: Research, Verification & Local LLM Scripting
- [ ] `research/` fetches primary sources and stores URLs + licenses in SQLite.
- [ ] `topics/` prevents duplicate topic slugs from entering production.
- [ ] `scripting/` generates structured 60–75s Short scripts via local Ollama (`qwen2.5:7b-instruct`).
- [ ] Graceful failure handling when internet or Ollama is unavailable.

## Stage 3: Voiceover, Blueprint Production & Quality Control
- [ ] `production/` generates offline narration `.wav` via Piper TTS.
- [ ] `production/` renders blueprint-style `.mp4` (cyan normal, red failure) via OpenMontage/Remotion or FFmpeg.
- [ ] `quality/` validates duration (60–75s), resolution, audio stream, and non-empty video.

## Stage 4: Approval Gate & YouTube Uploader Integration
- [ ] Explicit human approval state required in SQLite before any upload.
- [ ] `DRY_RUN=true` simulates upload without calling `youtubeuploader`.
- [ ] `youtubeuploader` uploads a `private` test video with `-metaJSON` and `-cache`.

## Stage 5: Unattended Scheduling & Recovery
- [ ] macOS `LaunchAgent` plist uses absolute paths and `Asia/Kolkata` timezone.
- [ ] Disk space check aborts render safely if free space < threshold.
- [ ] Error retry and OAuth expiration recovery verified.
