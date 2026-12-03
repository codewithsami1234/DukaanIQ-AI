import json
import re

from sqlalchemy import update
from sqlalchemy.orm import Session, selectinload

from app.ai.orchestrator import parse_utterance
from app.ai.parser import Draft, amounts_are_grounded
from app.core.dates import today
from app.core.errors import AppError
from app.core.money import format_money, format_qty
from app.models.entities import AISuggestion, Conversation, ConversationMessage, Customer, Product, Shop
from app.services.insights import answer_question


def parse_message(db: Session, shop: Shop, text: str, conversation_id: int | None) -> dict:
    conversation = _conversation(db, shop, conversation_id, text)
    draft = parse_utterance(text, today())
    _attach_records(db, shop.id, draft)
    _reject_ungrounded(text, draft)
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
    result = db.execute(
        update(AISuggestion)
        .where(AISuggestion.id == suggestion_id, AISuggestion.shop_id == shop_id, AISuggestion.status == "pending")
        .values(status="discarded")
    )
    if result.rowcount != 1:
        suggestion = db.get(AISuggestion, suggestion_id)
        if suggestion is None or suggestion.shop_id != shop_id:
            raise AppError("AI suggestion not found.", 404)
        raise AppError("This AI suggestion was already confirmed or discarded.", 409)
    db.commit()
    return {"id": suggestion_id, "status": "discarded"}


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


def _reject_ungrounded(text: str, draft: Draft) -> None:
    """A local or external draft cannot become a suggestion unless every figure is written down and named."""
    if not draft.recognized or draft.needs_clarification:
        return
    if not amounts_are_grounded(text, draft):
        draft.recognized = False
        draft.needs_clarification = True
        draft.clarification = "The amount or quantity is not written in the message, so I will not record it."
        draft.items = []
        draft.amount_paisa = None
        return
    if draft.type in {"sale", "purchase", "credit"} and draft.items and any(not item.matched or item.product_id is None for item in draft.items):
        draft.recognized = False
        draft.needs_clarification = True
        draft.clarification = "I can only use a product that is already saved in this shop."
        return
    if draft.type in {"credit", "repayment"} and draft.customer_id is None:
        draft.recognized = False
        draft.needs_clarification = True
        name = draft.customer_name or "that name"
        draft.clarification = f"I could not find a saved customer named {name}."


def posted_suggestion_is_grounded(db: Session, shop_id: int, suggestion_id: int, payload) -> None:
    """Reject a confirmation whose money, quantity, product, or customer is not in the original message."""
    suggestion = db.get(AISuggestion, suggestion_id)
    if suggestion is None or suggestion.shop_id != shop_id:
        raise AppError("AI suggestion not found.", 404)
    if suggestion.status != "pending":
        raise AppError("This AI suggestion was already confirmed or discarded.", 409)
    try:
        stored = json.loads(suggestion.parsed_json)
    except json.JSONDecodeError:
        stored = {}
    if not stored.get("recognized"):
        return
    from app.ai.parser import DraftItem

    items = [
        DraftItem(
            product_name=item.product_name,
            quantity_millis=item.quantity_millis,
            unit=item.unit,
            line_total_paisa=item.line_total_paisa,
            product_id=item.product_id,
            matched=item.product_id is not None,
        )
        for item in payload.items
    ]
    amount = payload.amount_paisa
    if items and amount is None:
        amount = sum(item.line_total_paisa for item in payload.items)
    posted = Draft(
        recognized=True,
        needs_clarification=False,
        clarification=None,
        type=payload.type,
        customer_name=None,
        customer_id=payload.customer_id,
        occurred_on=payload.occurred_on,
        date_assumed=False,
        description=payload.description,
        items=items,
        amount_paisa=amount,
    )
    if not amounts_are_grounded(suggestion.raw_text, posted):
        raise AppError("This confirmation does not match the amount written in the original message.", 400)
    products = db.query(Product).filter(Product.shop_id == shop_id).all()
    by_id = {product.id: product for product in products}
    for item in payload.items:
        product = by_id.get(item.product_id or -1)
        if product is None or not _product_mentioned(product, suggestion.raw_text):
            raise AppError("This confirmation names a product that is not in the original message.", 400)
    if payload.type in {"credit", "repayment"}:
        if stored.get("customer_id") is None or payload.customer_id != stored.get("customer_id"):
            raise AppError("This confirmation does not use the customer named in the original message.", 400)
        customer = db.get(Customer, payload.customer_id)
        if customer is None or customer.shop_id != shop_id or not _name_in_text(customer.name, suggestion.raw_text):
            raise AppError("This confirmation does not use the customer named in the original message.", 400)


def _name_in_text(name: str, text: str) -> bool:
    return re.search(rf"\b{re.escape(name.casefold())}\b", text.casefold()) is not None


def _product_mentioned(product: Product, text: str) -> bool:
    folded = text.casefold()
    if _name_in_text(product.name, folded) or product.name.casefold() in folded:
        return True
    tokens = [product.name.casefold(), *product.name.casefold().split()]
    for token in tokens:
        group = _alias_group(token)
        aliases = group or frozenset({token})
        if any(re.search(rf"\b{re.escape(alias)}\b", folded) for alias in aliases):
            return True
    return False


def _attach_records(db: Session, shop_id: int, draft: Draft) -> None:
    products = db.query(Product).filter(Product.shop_id == shop_id).all()
    customers = db.query(Customer).filter(Customer.shop_id == shop_id).all()
    if draft.customer_name:
        folded = draft.customer_name.casefold()
        matches = [customer for customer in customers if customer.name.casefold() == folded]
        if len(matches) > 1:
            draft.customer_id = None
            draft.recognized = False
            draft.needs_clarification = True
            listed = " or ".join(f"{customer.name} ({customer.phone or 'no phone'})" for customer in matches)
            draft.clarification = f"Which customer should I use: {listed}?"
        elif len(matches) == 1:
            draft.customer_id = matches[0].id
        elif draft.type in {"credit", "repayment"}:
            draft.notes.append(f"No saved customer named {draft.customer_name}. Add them before confirming.")
    if draft.subject_name:
        named, ambiguous = _match_product(draft.subject_name, products)
        if ambiguous:
            named = None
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
        product, ambiguous = _match_product(item.product_name, products)
        if ambiguous:
            names = " or ".join(sorted(row.name for row in ambiguous))
            draft.recognized = False
            draft.needs_clarification = True
            draft.clarification = f"Which product should I use: {names}?"
            item.product_id = None
            item.matched = False
            continue
        if product is None:
            if draft.type in {"sale", "purchase", "credit"}:
                draft.notes.append(f"{item.product_name} is not in inventory yet. Add it or pick a saved product before confirming.")
            continue
        item.product_id = product.id
        item.product_name = product.name
        item.matched = True
        item.unit = product.unit or item.unit


def _match_product(name: str, products: list[Product]) -> tuple[Product | None, list[Product]]:
    folded = name.casefold().strip()
    exact = [product for product in products if product.name.casefold().strip() == folded]
    if len(exact) == 1:
        return exact[0], []
    if len(exact) > 1:
        return None, exact
    group = _alias_group(folded)
    if group:
        aliased = [product for product in products if product.name.casefold().strip() in group]
        if len(aliased) == 1:
            return aliased[0], []
        if len(aliased) > 1:
            return None, aliased
    tokens = {token for token in folded.split() if token}
    if not tokens:
        return None, []
    contained = []
    for product in products:
        product_tokens = set(product.name.casefold().split())
        if product_tokens and (tokens <= product_tokens or product_tokens <= tokens):
            contained.append(product)
    if len(contained) == 1:
        return contained[0], []
    if len(contained) > 1:
        return None, contained
    return None, []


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
