#!/usr/bin/env bash
# Preflight Environment Diagnostic for Margin of Safety Agent (Apple Silicon)

set -u

PASS=0
WARN=0
FAIL=0

ok()   { echo "  [OK]   $1"; PASS=$((PASS+1)); }
warn() { echo "  [WARN] $1"; WARN=$((WARN+1)); }
fail() { echo "  [MISS] $1"; FAIL=$((FAIL+1)); }

echo "============================================================"
echo "  Margin of Safety Agent — Environment Preflight Diagnostic"
echo "============================================================"

# 1. Hardware & OS
ARCH=$(uname -m)
OS_VER=$(sw_vers -productVersion 2>/dev/null || echo "unknown")
RAM_BYTES=$(sysctl -n hw.memsize 2>/dev/null || echo 0)
RAM_GB=$((RAM_BYTES / 1024 / 1024 / 1024))
DISK_AVAIL=$(df -h / | awk 'NR==2 {print $4}')

echo ""
echo "--- Hardware & OS ---"
if [ "$ARCH" = "arm64" ]; then ok "Architecture: $ARCH (Apple Silicon)"; else warn "Architecture: $ARCH (expected arm64)"; fi
ok "macOS: $OS_VER"
if [ "$RAM_GB" -ge 16 ]; then ok "Unified Memory: ${RAM_GB} GB"; else warn "Unified Memory: ${RAM_GB} GB (16+ GB recommended for local LLM + rendering)"; fi
ok "Disk Available (/): $DISK_AVAIL"

# 2. Core Tooling
echo ""
echo "--- Core Tooling ---"
if command -v brew >/dev/null 2>&1; then
  ok "Homebrew: $(brew --version | head -n 1)"
else
  fail "Homebrew not found -> Install: /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
fi

if command -v git >/dev/null 2>&1; then
  ok "Git: $(git --version)"
else
  fail "Git not found -> Install: brew install git"
fi

if command -v python3 >/dev/null 2>&1; then
  PY_VER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")')
  PY_OK=$(python3 -c 'import sys; print(1 if sys.version_info >= (3, 10) else 0)')
  if [ "$PY_OK" -eq 1 ]; then
    ok "Python: $PY_VER (>= 3.10)"
  else
    fail "Python: $PY_VER (OpenMontage requires >= 3.10) -> Install: brew install python@3.12"
  fi
else
  fail "Python3 not found -> Install: brew install python@3.12"
fi

if command -v node >/dev/null 2>&1; then
  ok "Node.js: $(node --version)"
else
  fail "Node.js not found -> Install: brew install node@22"
fi

if command -v npm >/dev/null 2>&1; then
  ok "npm: $(npm --version)"
else
  fail "npm not found -> Install: brew install node@22"
fi

if command -v ffmpeg >/dev/null 2>&1; then
  ok "FFmpeg: $(ffmpeg -version 2>/dev/null | head -n 1)"
else
  fail "FFmpeg not found -> Install: brew install ffmpeg"
fi

# 3. AI, TTS & Publishing Stack
echo ""
echo "--- AI, TTS & Publishing Stack ---"
if command -v ollama >/dev/null 2>&1; then
  ok "Ollama: $(ollama --version 2>/dev/null || echo 'installed')"
  MODELS=$(ollama list 2>/dev/null | tail -n +2)
  if [ -n "$MODELS" ]; then
    ok "Ollama models installed:"
    echo "$MODELS" | sed 's/^/         /'
  else
    warn "No Ollama models found -> Pull recommended for 16GB RAM: ollama pull qwen2.5:7b-instruct"
  fi
else
  fail "Ollama not found -> Install: brew install ollama"
fi

if command -v piper >/dev/null 2>&1 || python3 -c "import piper" >/dev/null 2>&1; then
  ok "Piper TTS: installed"
else
  fail "Piper TTS not found -> Install: pip3 install piper-tts (or download binary from rhasspy/piper)"
fi

if command -v youtubeuploader >/dev/null 2>&1; then
  ok "youtubeuploader: $(youtubeuploader -version 2>/dev/null || echo 'installed')"
else
  fail "youtubeuploader not found -> Install: brew install youtubeuploader"
fi

# 4. OpenMontage
echo ""
echo "--- OpenMontage ---"
OM_DIR="${OPENMONTAGE_DIR:-}"
if [ -n "$OM_DIR" ] && [ -d "$OM_DIR" ]; then
  ok "OpenMontage directory found: $OM_DIR"
else
  warn "OPENMONTAGE_DIR not set or not found -> Clone: git clone https://github.com/OpenMontageInc/OpenMontage.git"
fi

# 5. Summary
echo ""
echo "============================================================"
echo "  Summary: $PASS OK | $WARN WARN | $FAIL MISSING"
echo "============================================================"

if [ "$FAIL" -gt 0 ]; then
  exit 1
fi
exit 0
