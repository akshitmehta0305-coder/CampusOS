"""Provider-independent AI explanation service with strict deterministic fallback."""
from collections import deque
from datetime import datetime, timezone
import logging
import time
from typing import Any

import httpx

from app.core.config import get_settings


logger = logging.getLogger("campusos.ai")


class AIInsightService:
    """Explains backend-computed campus intelligence safely without inventing facts."""

    _request_timestamps: deque[float] = deque(maxlen=120)

    @classmethod
    def _check_rate_limit(cls, limit_per_min: int) -> bool:
        now = time.time()
        while cls._request_timestamps and now - cls._request_timestamps[0] > 60.0:
            cls._request_timestamps.popleft()
        if len(cls._request_timestamps) >= limit_per_min:
            return False
        cls._request_timestamps.append(now)
        return True

    @classmethod
    def health_status(cls) -> dict[str, Any]:
        settings = get_settings()
        return {
            "provider": settings.ai_provider if settings.is_ai_configured else "deterministic-local-fallback",
            "external_ai_configured": settings.is_ai_configured,
            "rate_limit_per_min": settings.ai_rate_limit_per_min,
            "policy": "LLM is restricted to summarizing verified backend metrics; numerical forecasts and availability are never LLM-generated.",
        }

    @classmethod
    def explain_intelligence(
        cls,
        *,
        campus_name: str,
        insights: list[dict[str, Any]],
        heatmap: list[dict[str, Any]],
        scenario: str,
    ) -> dict[str, Any]:
        """Return natural-language explanation using configured LLM or deterministic local synthesis."""
        settings = get_settings()
        deterministic = cls._deterministic_summary(
            campus_name=campus_name,
            insights=insights,
            heatmap=heatmap,
            scenario=scenario,
        )

        if not settings.is_ai_configured:
            return {
                "mode": "deterministic_fallback",
                "provider": "local-analytics-engine",
                "summary": deterministic,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }

        if not cls._check_rate_limit(settings.ai_rate_limit_per_min):
            logger.warning("AI explanation rate limit reached; using deterministic fallback.")
            return {
                "mode": "deterministic_fallback_ratelimit",
                "provider": "local-analytics-engine",
                "summary": deterministic,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }

        try:
            summary = cls._call_external_provider(
                campus_name=campus_name,
                insights=insights,
                heatmap=heatmap,
                scenario=scenario,
            )
            return {
                "mode": "llm_explanation",
                "provider": settings.ai_provider,
                "summary": summary or deterministic,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:
            # Never log raw API key or headers
            logger.warning("External AI call failed (%s); falling back to deterministic summary.", type(exc).__name__)
            return {
                "mode": "deterministic_fallback_error",
                "provider": "local-analytics-engine",
                "summary": deterministic,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }

    @staticmethod
    def _deterministic_summary(
        *,
        campus_name: str,
        insights: list[dict[str, Any]],
        heatmap: list[dict[str, Any]],
        scenario: str,
    ) -> str:
        top_zone = heatmap[0] if heatmap else None
        active_alerts = [i for i in insights if i.get("status") == "active"]
        gap_zones = [z["zone_name"] for z in heatmap if z.get("peak_supply_gap", 0) > 0]
        parts = [
            f"Campus Intelligence Summary for {campus_name} (scenario: {scenario}, deterministic analytics):",
        ]
        if top_zone:
            parts.append(
                f"Highest projected pressure is in {top_zone['zone_name']} at ~{top_zone['peak_demand_units']} orders/hr "
                f"around {top_zone['peak_hour']:02d}:00 vs {top_zone['available_capacity_units']} orders/hr local capacity."
            )
        if gap_zones:
            parts.append(
                f"Supply-demand deficit detected in {', '.join(gap_zones[:3])}. "
                "Operators in adjacent zones should increase prep capacity or pre-position popular meal combos."
            )
        else:
            parts.append("Current active outlet capacity covers projected demand across mapped campus zones.")
        if active_alerts:
            parts.append(f"Top operational priority: {active_alerts[0]['title']} — {active_alerts[0]['recommended_interpretation']}")
        return " ".join(parts)

    @staticmethod
    def _call_external_provider(
        *,
        campus_name: str,
        insights: list[dict[str, Any]],
        heatmap: list[dict[str, Any]],
        scenario: str,
    ) -> str:
        settings = get_settings()
        prompt_payload = {
            "campus": campus_name,
            "scenario": scenario,
            "top_zones": heatmap[:3],
            "alerts": [{"title": i["title"], "desc": i["description"]} for i in insights[:3]],
        }
        system_msg = (
            "You are an operations analyst for Swiggy CampusOS. Summarize ONLY the provided backend metrics "
            "in 3 concise sentences. Do not invent numbers, restaurants, or live partnerships."
        )

        if settings.ai_provider == "openai_compatible" and settings.ai_base_url:
            resp = httpx.post(
                f"{settings.ai_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.ai_api_key}"},
                json={
                    "model": settings.ai_model or "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": str(prompt_payload)},
                    ],
                    "max_tokens": 180,
                    "temperature": 0.2,
                },
                timeout=8.0,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

        return ""
