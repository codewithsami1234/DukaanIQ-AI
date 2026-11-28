"""Optional HTTP AI provider.

This is not connected unless AI_PROVIDER=external and both AI_PROVIDER_URL and
AI_PROVIDER_API_KEY are set. Responses are ignored unless every quantity and
amount already appears in the user's text.
"""

from datetime import date

import httpx

from app.ai.parser import Draft, DraftItem, amounts_are_grounded
from app.core.config import get_settings


class ExternalAIProvider:
    name = "external"

    def __init__(self) -> None:
        settings = get_settings()
        self.url = settings.ai_provider_url.strip()
        self.api_key = settings.ai_provider_api_key.strip()

    def available(self) -> bool:
        return bool(self.url and self.api_key)

    def parse(self, text: str, today: date) -> Draft | None:
        if not self.available():
            return None
        try:
            response = httpx.post(
                self.url,
                json={"text": text, "today": today.isoformat()},
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=8.0,
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError):
            return None
        draft = _draft_from_payload(payload, text)
        if draft is None or not amounts_are_grounded(text, draft):
            return None
        draft.provider = self.name
        return draft

    def explain(self, template_key: str, values: dict[str, str], language: str) -> str:
        # Explanations stay on the local templates so figures cannot be rewritten.
        del template_key, values, language
        return ""


def _draft_from_payload(payload: dict, source: str) -> Draft | None:
    if not isinstance(payload, dict):
        return None
    try:
        items = []
        for raw in payload.get("items") or []:
            items.append(
                DraftItem(
                    product_name=str(raw["product_name"]).strip(),
                    quantity_millis=int(raw["quantity_millis"]),
                    unit=str(raw.get("unit") or "piece"),
                    line_total_paisa=int(raw["line_total_paisa"]),
                )
            )
        amount = payload.get("amount_paisa")
        draft = Draft(
            recognized=bool(payload.get("recognized")),
            needs_clarification=bool(payload.get("needs_clarification")),
            clarification=payload.get("clarification"),
            type=payload.get("type"),
            customer_name=payload.get("customer_name"),
            customer_id=None,
            occurred_on=date.fromisoformat(payload["occurred_on"]) if payload.get("occurred_on") else None,
            date_assumed=bool(payload.get("date_assumed")),
            description=str(payload.get("description") or source)[:500],
            items=items,
            amount_paisa=int(amount) if amount is not None else None,
            notes=list(payload.get("notes") or []),
            language=str(payload.get("language") or "english"),
        )
    except (KeyError, TypeError, ValueError):
        return None
    return draft
