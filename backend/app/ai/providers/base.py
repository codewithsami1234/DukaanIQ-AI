from datetime import date
from typing import Protocol

from app.ai.parser import Draft


class TransactionAI(Protocol):
    name: str

    def parse(self, text: str, today: date) -> Draft | None: ...

    def explain(self, template_key: str, values: dict[str, str], language: str) -> str: ...
