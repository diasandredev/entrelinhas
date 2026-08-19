import json
import logging
import re
import time
from typing import Any, Dict, List, Optional
import requests

from .prompts import SYSTEM_PROMPT, build_translation_prompt

logger = logging.getLogger(__name__)


class OllamaClient:
    """HTTP client for communicating with the local Ollama API."""

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "translategemma:latest",
        timeout: int = 120,
        max_retries: int = 3,
        temperature: float = 0.2,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.temperature = temperature

        # Real-time speed metrics
        self.total_tokens_generated = 0
        self.total_eval_duration_sec = 0.0
        self.last_tok_per_sec = 0.0

    def check_connection(self) -> bool:
        """Verifies if the Ollama server is reachable."""
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            return resp.status_code == 200
        except Exception as e:
            logger.debug(f"Failed to connect to Ollama: {e}")
            return False

    def list_models(self) -> List[str]:
        """Returns the list of available models on the local Ollama instance."""
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                return [m.get("name", "") for m in data.get("models", [])]
        except Exception as e:
            logger.debug(f"Error listing models: {e}")
        return []

    def sanitize_output(self, raw_text: str, source_text: Optional[str] = None) -> str:
        """Cleans LLM response removing conversational prefixes, code blocks, and hallucinations."""
        text = raw_text.strip()

        # Remove markdown fences ```html or ```
        code_block_match = re.match(r"^```(?:[a-zA-Z0-9_-]+)?\s*\n?(.*?)\n?```$", text, re.DOTALL)
        if code_block_match:
            text = code_block_match.group(1).strip()

        # Remove known conversational prefixes
        text = re.sub(
            r"^(?:Here is the translation|Translation|Tradução|Aqui está a tradução):\s*",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()

        # If source text was a short title (<= 5 words), ensure translation is a single line
        if source_text:
            src_words = len(source_text.split())
            if src_words <= 5 and "\n" not in source_text.strip():
                lines = [l.strip() for l in text.splitlines() if l.strip()]
                if lines:
                    text = lines[0]

        # Remove extraneous outer quotes
        if text.startswith('"') and text.endswith('"') and len(text) >= 2:
            text = text[1:-1].strip()

        return text

    def translate(
        self,
        text: str,
        target_lang: str,
        source_lang: Optional[str] = None,
        context_paragraphs: Optional[List[str]] = None,
        custom_style: Optional[str] = None,
    ) -> str:
        """Sends text for translation to Ollama with retry control and output sanitization."""
        if not text.strip():
            return text

        prompt = build_translation_prompt(
            text=text,
            target_lang=target_lang,
            source_lang=source_lang,
            context_paragraphs=context_paragraphs,
            custom_style=custom_style,
        )

        payload: Dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "system": SYSTEM_PROMPT,
            "stream": False,
            "options": {
                "temperature": self.temperature,
            },
        }

        url = f"{self.base_url}/api/generate"

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = requests.post(url, json=payload, timeout=self.timeout)
                if resp.status_code == 200:
                    data = resp.json()
                    response_text = data.get("response", "")

                    # Collect tokens per second metrics from Ollama
                    eval_count = data.get("eval_count", 0)
                    eval_duration = data.get("eval_duration", 0)
                    if eval_count > 0 and eval_duration > 0:
                        duration_sec = eval_duration / 1e9
                        self.last_tok_per_sec = round(eval_count / duration_sec, 1)
                        self.total_tokens_generated += eval_count
                        self.total_eval_duration_sec += duration_sec

                    cleaned = self.sanitize_output(response_text, source_text=text)
                    if cleaned:
                        return cleaned
                    return response_text.strip()
                else:
                    logger.warning(
                        f"Ollama returned status {resp.status_code} on attempt {attempt}: {resp.text}"
                    )
            except (requests.RequestException, Exception) as e:
                logger.warning(f"Error requesting Ollama (attempt {attempt}/{self.max_retries}): {e}")
                if attempt < self.max_retries:
                    time.sleep(2 * attempt)

        raise RuntimeError(
            f"Failed to translate text after {self.max_retries} attempts. Make sure Ollama is running and model '{self.model}' is loaded."
        )

    def benchmark(self, target_lang: str = "Portuguese (Brazil)") -> float:
        """
        Runs a short calibration translation to measure speed in tokens/second.
        Returns speed in tok/s.
        """
        sample = (
            "The morning sun broke through the thick canopy of ancient trees, "
            "casting long golden shadows across the damp forest floor."
        )
        try:
            self.translate(sample, target_lang=target_lang, source_lang="English")
            return self.last_tok_per_sec
        except Exception as e:
            logger.debug(f"Speed benchmark error: {e}")
            return 0.0

    def get_average_speed(self) -> float:
        """Returns the accumulated average speed in tokens/second."""
        if self.total_eval_duration_sec > 0 and self.total_tokens_generated > 0:
            return round(self.total_tokens_generated / self.total_eval_duration_sec, 1)
        return self.last_tok_per_sec
