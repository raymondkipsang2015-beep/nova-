"""Runtime configuration for NOVA AI."""

from __future__ import annotations

import os
from dataclasses import dataclass

from nova_core.types import ReasoningLevel


@dataclass
class NovaConfig:
    mode: str = "online"  # "online" | "offline"
    reasoning_level: ReasoningLevel = ReasoningLevel.NORMAL
    db_path: str = "data/nova_memory.db"
    postgres_dsn: str = ""
    cache_ttl_hours: int = 24
    research_timeout_sec: float = 6.0
    max_input_chars: int = 8000
    user_agent: str = "NOVA-AI-ResearchBot/1.0 (+https://nova-computational.local; independent-engine)"

    # Configurable external research providers (information sources only)
    searxng_base_url: str = ""
    google_cse_api_key: str = ""
    google_cse_cx: str = ""

    # Travelly external provider credentials
    travelly_api_key: str = ""
    travelly_base_url: str = ""

    @classmethod
    def from_env(
        cls,
        db_path_override: str | None = None,
        mode_override: str | None = None,
        level_override: str | None = None,
    ) -> "NovaConfig":
        mode = (mode_override or os.environ.get("NOVA_MODE", "online")).strip().lower()
        if mode not in ("online", "offline"):
            mode = "online"

        raw_lvl = (level_override or os.environ.get("NOVA_REASONING_LEVEL", "NORMAL")).strip().upper()
        try:
            lvl = ReasoningLevel(raw_lvl)
        except ValueError:
            lvl = ReasoningLevel.NORMAL

        return cls(
            mode=mode,
            reasoning_level=lvl,
            db_path=db_path_override or os.environ.get("NOVA_DB_PATH", "data/nova_memory.db"),
            postgres_dsn=os.environ.get("NOVA_POSTGRES_DSN", ""),
            cache_ttl_hours=int(os.environ.get("NOVA_CACHE_TTL_HOURS", "24")),
            research_timeout_sec=float(os.environ.get("NOVA_RESEARCH_TIMEOUT", "6.0")),
            searxng_base_url=os.environ.get("SEARXNG_BASE_URL", "").strip(),
            google_cse_api_key=os.environ.get("GOOGLE_CSE_API_KEY", "").strip(),
            google_cse_cx=os.environ.get("GOOGLE_CSE_CX", "").strip(),
            travelly_api_key=os.environ.get("TRAVELLY_API_KEY", "").strip(),
            travelly_base_url=os.environ.get("TRAVELLY_BASE_URL", "").strip(),
        )
