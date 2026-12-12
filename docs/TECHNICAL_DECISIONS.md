# Technical Decisions — Margin of Safety Agent

## 1. Hardware Baseline (Verified)
- **Machine:** Apple Silicon (`arm64`), macOS `26.6.2`.
- **Unified Memory:** **16 GB** (`17179869184` bytes).
- **Disk:** 180 GB available on `/`.
- **Implication:** With 16 GB unified memory shared between macOS, Node/Remotion rendering, and local LLM inference, we must use 7B–8B quantized models (4-bit) rather than 32B+ models, and run LLM inference sequentially before video rendering.

## 2. Local LLM Backend: Ollama (Independent Layer)
- **Decision:** Use Ollama via HTTP (`http://localhost:11434/api/generate` or `/api/chat`) from our Python `research/` and `scripting/` modules.
- **Recommended Model (for 16 GB RAM):** `qwen2.5:7b-instruct` (or `llama3.1:8b-instruct`), ~4.7 GB RAM footprint in 4-bit quantization.
- **Rationale:** OpenMontage's native Ollama/LM Studio integration is documented as coming soon / evolving, and OpenMontage is primarily designed to be driven by an interactive coding assistant. By keeping Ollama in our own Python intelligence layer, we maintain full control, structured JSON outputs, and zero-cost local execution.

## 3. Video Production: OpenMontage + Remotion
- **Decision:** Use OpenMontage's Remotion-based composition (`remotion-composer`) and/or FFmpeg pipeline for blueprint-style animated schematics.
- **Prerequisite Gap Found:** System Python is `3.9.6`, whereas OpenMontage requires **Python 3.10+**. `ffmpeg` is also currently missing. Both must be installed via Homebrew (`brew install python@3.12 ffmpeg`).

## 4. Voiceover: Piper TTS
- **Decision:** Use Piper TTS (`piper-tts`) for offline, ₹0 documentary narration.
- **Rationale:** Fast on Apple Silicon, zero API cost, deterministic `.wav` output. Voice models (`.onnx` + `.onnx.json`, ~60–100 MB each) will be stored outside Git in `data/voices/`.

## 5. YouTube Publishing: `porjo/youtubeuploader`
- **Decision:** Use `porjo/youtubeuploader` via Homebrew (`brew install youtubeuploader`).
- **Rationale:** Supports `-metaJSON`, `-thumbnail`, `-caption`, `-playlistID`, `-privacy`, and `-cache` (`request.token`) for unattended OAuth token reuse.
- **Security:** `client_secrets.json` and `request.token` must be stored in `~/.config/margin-of-safety/` (outside Git).

## 6. Persistence: SQLite
- **Decision:** Use Python's built-in `sqlite3` with foreign keys enabled.
- **Rationale:** Zero setup, single-file ACID persistence, sufficient for daily/weekly single-machine orchestration.
