"""Travelly external provider connector for NOVA AI.

Strictly separated from NOVA's internal intelligence engine.
Never invents endpoints or fake travel bookings; requires explicit API credentials
and base URL configured via environment variables.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any

from nova_core.config import NovaConfig


class TravellyProvider:
    def __init__(self, config: NovaConfig):
        self.config = config

    def is_configured(self) -> bool:
        return bool(self.config.travelly_api_key and self.config.travelly_base_url)

    def handle_travel_query(self, query: str) -> dict[str, Any]:
        if self.config.mode == "offline":
            return {
                "available": False,
                "reason": "offline_mode",
                "message": "Travelly external API queries are unavailable while NOVA is running in offline mode.",
            }

        if not self.is_configured():
            return {
                "available": False,
                "reason": "unconfigured_credentials",
                "message": (
                    "Travelly integration is wired as an external provider adapter, but `TRAVELLY_API_KEY` and "
                    "`TRAVELLY_BASE_URL` are not configured in the environment. NOVA does not fabricate flight, hotel, "
                    "or booking data without an authenticated Travelly endpoint."
                ),
            }

        # When configured, query the official configured base URL health/search contract
        base = self.config.travelly_base_url.rstrip("/")
        qs = urllib.parse.urlencode({"q": query})
        url = f"{base}/search?{qs}"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {self.config.travelly_api_key}",
                "Accept": "application/json",
                "User-Agent": self.config.user_agent,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.config.research_timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            return {
                "available": True,
                "provider": "Travelly",
                "data": data,
                "message": "Retrieved live response from configured Travelly endpoint.",
            }
        except Exception as exc:
            return {
                "available": False,
                "reason": "upstream_error",
                "message": f"Travelly request to `{base}/search` failed: {exc}",
            }
