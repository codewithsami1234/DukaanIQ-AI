import json

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_shop, get_current_user
from app.core.rate_limit import enforce_parse
from app.db.session import get_db
from app.models.entities import Shop, User
from app.schemas.dto import AskIn, ParseIn
from app.services.assistant import ask_question, discard_suggestion, get_conversation, list_conversations, parse_message

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.post("/parse")
def parse(
    payload: ParseIn,
    request: Request,
    shop: Shop = Depends(get_current_shop),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    enforce_parse(request, user.id)
    return parse_message(db, shop, payload.text, payload.conversation_id)


@router.post("/ask")
def ask(payload: AskIn, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    return ask_question(db, shop, payload.question, payload.conversation_id)


@router.get("/conversations")
def conversations(shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    rows = list_conversations(db, shop.id)
    return {
        "items": [{"id": row.id, "title": row.title, "created_at": row.created_at} for row in rows],
        "total": len(rows),
    }


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    row = get_conversation(db, shop.id, conversation_id)
    return {
        "id": row.id,
        "title": row.title,
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "payload": json.loads(message.payload_json) if message.payload_json else None,
                "created_at": message.created_at,
            }
            for message in row.messages
        ],
    }


@router.post("/suggestions/{suggestion_id}/discard")
def discard(suggestion_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    return discard_suggestion(db, shop.id, suggestion_id)
