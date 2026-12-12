"""Local LLM provider abstraction (Mock + future Ollama)."""

from abc import ABC, abstractmethod
import json
from typing import Any, Dict
import urllib.error
import urllib.request


class LLMError(Exception):
    """Raised when local LLM inference fails or times out."""


class LLMProvider(ABC):
    """Abstract interface for structured JSON generation."""

    @abstractmethod
    def generate_json(self, prompt: str, timeout_sec: float = 30.0) -> Dict[str, Any]:
        """Generate a structured JSON dictionary from a prompt."""


class MockLLMProvider(LLMProvider):
    """Deterministic offline LLM provider for testing without Ollama."""

    def generate_json(self, prompt: str, timeout_sec: float = 30.0) -> Dict[str, Any]:
        return {
            "central_question": "What caused the primary engineering failure and how was it redesigned?",
            "system_description": "Machine-generated summary pending human verification.",
            "normal_operating_conditions": "Design-basis operating envelope.",
            "sequence_of_failure": [
                "Initial design or operational anomaly",
                "Propagation through critical load/control path",
                "System failure event",
            ],
            "investigator_findings": "Pending primary-report verification.",
            "corrective_actions": "Pending primary-report verification.",
            "engineering_lessons": "Verify assumptions under off-nominal conditions.",
            "unresolved_questions": ["Confirm exact numerical margins from primary report."],
            "generated_by": "mock_llm_pending_verification",
        }


class OllamaLLMProvider(LLMProvider):
    """Ollama HTTP API provider (untested until Ollama is installed locally).

    Recommended model for 16 GB Apple Silicon M4: qwen2.5:7b-instruct (4-bit quantized, ~4.7 GB RAM).
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "qwen2.5:7b-instruct",
        max_retries: int = 1,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_retries = max_retries

    def is_available(self, timeout_sec: float = 2.0) -> bool:
        """Check whether the local Ollama server is reachable and has the configured model."""
        try:
            req = urllib.request.Request(f"{self.base_url}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name", "") for m in data.get("models", [])]
                return any(self.model in m for m in models)
        except Exception:
            return False

    def generate_json(self, prompt: str, timeout_sec: float = 30.0) -> Dict[str, Any]:
        url = f"{self.base_url}/api/generate"
        payload = json.dumps(
            {"model": self.model, "prompt": prompt, "stream": False, "format": "json"}
        ).encode("utf-8")
        last_err: Exception = LLMError("Unknown error")
        for _ in range(self.max_retries + 1):
            req = urllib.request.Request(
                url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    parsed = json.loads(data.get("response", "{}"))
                    if not isinstance(parsed, dict):
                        raise LLMError("Ollama response was not a JSON object")
                    return parsed
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, LLMError) as exc:
                last_err = exc
        raise LLMError(f"Ollama inference failed: {last_err}") from last_err
