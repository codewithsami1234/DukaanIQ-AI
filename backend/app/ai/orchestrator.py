from datetime import date

from app.ai.parser import Draft
from app.ai.providers.external import ExternalAIProvider
from app.ai.providers.local import LocalAIProvider
from app.core.config import get_settings

local_provider = LocalAIProvider()
external_provider = ExternalAIProvider()


def parse_utterance(text: str, today: date) -> Draft:
    settings = get_settings()
    if settings.ai_provider == "external" and external_provider.available():
        draft = external_provider.parse(text, today)
        if draft is not None and draft.recognized and not draft.needs_clarification:
            return draft
    return local_provider.parse(text, today)


def explain(template_key: str, values: dict[str, str], language: str) -> str:
    return local_provider.explain(template_key, values, language)
