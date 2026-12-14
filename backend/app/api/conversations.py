"""HTTP endpoints for the signed-in user's conversation history."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select

from app.db.session import session_factory
from app.modules.auth.local import current_user
from app.modules.chat.models import Conversation, Message
from app.modules.chat.service import owned, owner

router = APIRouter(prefix="/api/conversations")


@router.get("")
def conversations(
    response: Response, username: str = Depends(current_user), offset: int = Query(0, ge=0)
):
    response.headers["Cache-Control"] = "no-store"
    with session_factory()() as session:
        user = owner(session, username)
        rows = session.scalars(
            select(Conversation)
            .where(Conversation.user_id == user.id)
            .order_by(Conversation.updated_at.desc(), Conversation.id)
            .offset(offset)
            .limit(50)
        ).all()
        return [{"id": str(c.id), "title": c.title, "updated_at": c.updated_at} for c in rows]


@router.get("/{conversation_id}")
def messages(
    conversation_id: UUID,
    response: Response,
    username: str = Depends(current_user),
    offset: int = Query(0, ge=0),
):
    response.headers["Cache-Control"] = "no-store"
    with session_factory()() as session:
        user = owner(session, username)
        conv = owned(session, user, conversation_id)
        rows = session.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at, Message.id)
            .offset(offset)
            .limit(100)
        ).all()
        return {
            "id": str(conv.id),
            "title": conv.title,
            "messages": [
                {"id": str(m.id), "role": m.role, "content": m.content, "sources": m.sources}
                for m in rows
            ],
        }
