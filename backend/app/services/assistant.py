import json
import re

from sqlalchemy.orm import Session, selectinload

from app.ai.orchestrator import parse_utterance
from app.ai.parser import Draft
from app.core.dates import today
from app.core.errors import AppError
from app.core.money import format_money, format_qty
from app.models.entities import AISuggestion, Conversation, ConversationMessage, Customer, Product, Shop
from app.services.insights import answer_question


def parse_message(db: Session, shop: Shop, text: str, conversation_id: int | None) -> dict:
    conversation = _conversation(db, shop, conversation_id, text)
    draft = parse_utterance(text, today())
    _attach_records(db, shop.id, draft)
    message = _summary(draft, shop.currency)
    suggestion_id = None
    if draft.recognized and not draft.needs_clarification:
        suggestion = AISuggestion(
            shop_id=shop.id,
            conversation_id=conversation.id,
            raw_text=text.strip(),
            parsed_json=json.dumps(draft.to_dict()),
            status="pending",
        )
        db.add(suggestion)
        db.flush()
        suggestion_id = suggestion.id
    db.add(ConversationMessage(conversation_id=conversation.id, role="user", content=text.strip()))
    db.add(
        ConversationMessage(
            conversation_id=conversation.id,
            role="assistant",
            content=message,
            payload_json=json.dumps({"draft": draft.to_dict(), "suggestion_id": suggestion_id}),
        )
    )
    db.commit()
    return {
        "conversation_id": conversation.id,
        "suggestion_id": suggestion_id,
        "message": message,
        "draft": draft.to_dict(),
    }


def ask_question(db: Session, shop: Shop, question: str, conversation_id: int | None) -> dict:
    conversation = _conversation(db, shop, conversation_id, question)
    result = answer_question(db, shop, question)
    db.add(ConversationMessage(conversation_id=conversation.id, role="user", content=question.strip()))
    db.add(
        ConversationMessage(
            conversation_id=conversation.id,
            role="assistant",
            content=result["answer"],
            payload_json=json.dumps(result),
        )
    )
    db.commit()
    result["conversation_id"] = conversation.id
    return result


def discard_suggestion(db: Session, shop_id: int, suggestion_id: int) -> dict:
    suggestion = db.get(AISuggestion, suggestion_id)
    if suggestion is None or suggestion.shop_id != shop_id:
        raise AppError("AI suggestion not found.", 404)
    if suggestion.status != "pending":
        raise AppError("This AI suggestion was already confirmed or discarded.", 409)
    suggestion.status = "discarded"
    db.commit()
    return {"id": suggestion.id, "status": suggestion.status}


def list_conversations(db: Session, shop_id: int) -> list[Conversation]:
    return (
        db.query(Conversation)
        .filter(Conversation.shop_id == shop_id)
        .order_by(Conversation.id.desc())
        .limit(30)
        .all()
    )


def get_conversation(db: Session, shop_id: int, conversation_id: int) -> Conversation:
    conversation = (
        db.query(Conversation)
        .options(selectinload(Conversation.messages))
        .filter(Conversation.id == conversation_id, Conversation.shop_id == shop_id)
        .one_or_none()
    )
    if conversation is None:
        raise AppError("Conversation not found.", 404)
    return conversation


def _conversation(db: Session, shop: Shop, conversation_id: int | None, text: str) -> Conversation:
    if conversation_id is None:
        title = text.strip().replace("\n", " ")[:80] or "New conversation"
        conversation = Conversation(shop_id=shop.id, title=title)
        db.add(conversation)
        db.flush()
        return conversation
    return get_conversation(db, shop.id, conversation_id)


# English and Roman Urdu names for the same grocery item. Matching is case-insensitive
# and only replaces the spoken name with the product already saved in inventory.
ALIAS_GROUPS = (
    frozenset({"cheeni", "chini", "sugar", "shakkar", "shakar"}),
    frozenset({"atta", "aata", "flour"}),
    frozenset({"chawal", "chaval", "rice"}),
    frozenset({"tel", "oil"}),
    frozenset({"doodh", "dudh", "milk"}),
    frozenset({"chai", "tea"}),
    frozenset({"namak", "salt"}),
)


def _alias_group(name: str) -> frozenset[str] | None:
    token = name.casefold().strip()
    for group in ALIAS_GROUPS:
        if token in group:
            return group
    return None


def _attach_records(db: Session, shop_id: int, draft: Draft) -> None:
    products = db.query(Product).filter(Product.shop_id == shop_id).all()
    customers = db.query(Customer).filter(Customer.shop_id == shop_id).all()
    if draft.customer_name:
        match = next((customer for customer in customers if customer.name.casefold() == draft.customer_name.casefold()), None)
        if match:
            draft.customer_id = match.id
        elif draft.type in {"credit", "repayment"}:
            draft.notes.append(f"No saved customer named {draft.customer_name}. Add them before confirming.")
    if draft.subject_name:
        named = _match_product(draft.subject_name, products)
        if named and named.name != draft.subject_name and draft.clarification:
            draft.clarification = re.sub(
                rf"\b{re.escape(draft.subject_name)}\b",
                named.name,
                draft.clarification,
            )
            draft.subject_name = named.name
    seen_notes: set[str] = set()
    unique_notes: list[str] = []
    for note in draft.notes:
        if note and note not in seen_notes and note != draft.clarification:
            seen_notes.add(note)
            unique_notes.append(note)
    draft.notes = unique_notes
    for item in draft.items:
        product = _match_product(item.product_name, products)
        if product is None:
            if draft.type in {"sale", "purchase", "credit"}:
                draft.notes.append(f"{item.product_name} is not in inventory yet. Add it or pick a saved product before confirming.")
            continue
        item.product_id = product.id
        item.product_name = product.name
        item.matched = True
        item.unit = product.unit or item.unit


def _match_product(name: str, products: list[Product]) -> Product | None:
    folded = name.casefold().strip()
    exact = [product for product in products if product.name.casefold() == folded]
    if exact:
        return exact[0]
    group = _alias_group(folded)
    if group:
        aliased = [product for product in products if product.name.casefold().strip() in group]
        if aliased:
            return aliased[0]
    tokens = set(folded.split())
    best: Product | None = None
    score = 0
    for product in products:
        product_tokens = set(product.name.casefold().split())
        if product_tokens and (product_tokens <= tokens or tokens <= product_tokens):
            overlap = len(product_tokens & tokens)
            if overlap > score:
                best = product
                score = overlap
    return best


def _summary(draft: Draft, currency: str) -> str:
    if not draft.recognized or draft.needs_clarification:
        return draft.clarification or "I could not extract a transaction."
    pieces: list[str] = []
    for item in draft.items:
        pieces.append(
            f"{item.product_name} {format_qty(item.quantity_millis)} {item.unit} = {format_money(item.line_total_paisa, currency)}"
        )
    if not pieces and draft.amount_paisa is not None:
        pieces.append(format_money(draft.amount_paisa, currency))
    detail = "; ".join(pieces)
    who = f" Customer: {draft.customer_name}." if draft.customer_name else ""
    when = draft.occurred_on.isoformat() if draft.occurred_on else ""
    if draft.language == "english":
        return f"Extracted {draft.type}: {detail}.{who} Date: {when}. Nothing is saved until you confirm."
    return f"Ye {draft.type} samajh aayi: {detail}.{who} Tareekh: {when}. Confirm se pehle kuch save nahi hoga."
