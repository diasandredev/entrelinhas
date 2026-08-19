from collections import deque
from typing import List, Tuple


class ContextManager:
    """Manages a sliding context window to maintain narrative coherence during translation."""

    def __init__(self, max_size: int = 3):
        self.max_size = max_size
        self.history: deque[Tuple[str, str]] = deque(maxlen=max_size)

    def add(self, source_text: str, translated_text: str):
        """Adds a source paragraph and its translation to recent history."""
        clean_src = source_text.strip()
        clean_tgt = translated_text.strip()
        if clean_src and clean_tgt:
            self.history.append((clean_src, clean_tgt))

    def get_source_context(self) -> List[str]:
        """Returns recent source paragraphs as reference context."""
        return [src for src, _ in self.history]

    def get_translated_context(self) -> List[str]:
        """Returns recent translated paragraphs."""
        return [tgt for _, tgt in self.history]

    def reset(self):
        """Resets the context window (called at chapter boundaries)."""
        self.history.clear()
