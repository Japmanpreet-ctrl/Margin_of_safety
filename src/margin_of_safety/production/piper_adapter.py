"""Offline Piper TTS narration adapter."""

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
from typing import Optional


class PiperError(Exception):
    """Raised when Piper TTS is unavailable, model is missing, or synthesis fails."""


@dataclass
class NarrationResult:
    wav_path: Path
    voice_model: str
    duration_sec: float
    size_bytes: int


class PiperAdapter:
    """Offline TTS adapter wrapping Piper CLI and FFprobe duration checks."""

    def __init__(
        self,
        piper_bin: str = "piper",
        model_path: Optional[Path] = None,
        ffprobe_bin: str = "ffprobe",
    ) -> None:
        self.piper_bin = piper_bin
        self.model_path = model_path
        self.ffprobe_bin = ffprobe_bin

    def is_available(self) -> bool:
        return shutil.which(self.piper_bin) is not None

    def validate_model(self) -> None:
        if self.model_path is None or not self.model_path.exists():
            raise PiperError(
                f"Piper voice model not found at {self.model_path}. "
                "Download with: python -m piper.download_voices --download-dir ~/.piper/models en_US-lessac-medium"
            )

    def probe_duration(self, wav_path: Path) -> float:
        if not shutil.which(self.ffprobe_bin):
            return 0.0
        proc = subprocess.run(
            [
                self.ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(wav_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return 0.0
        try:
            return round(float(proc.stdout.strip()), 2)
        except ValueError:
            return 0.0

    def synthesize(self, text: str, output_wav: Path) -> NarrationResult:
        if not self.is_available():
            raise PiperError(f"Piper binary '{self.piper_bin}' is not installed.")
        self.validate_model()
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [self.piper_bin, "--model", str(self.model_path), "--output_file", str(output_wav)],
            input=text,
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            raise PiperError(f"Piper synthesis failed: {proc.stderr.strip()}")
        if not output_wav.exists() or output_wav.stat().st_size < 44:
            raise PiperError(f"Generated WAV is empty or corrupt: {output_wav}")
        return NarrationResult(
            wav_path=output_wav,
            voice_model=self.model_path.stem if self.model_path else "unknown",
            duration_sec=self.probe_duration(output_wav),
            size_bytes=output_wav.stat().st_size,
        )
