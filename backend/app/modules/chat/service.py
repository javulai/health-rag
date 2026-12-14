"""Ownership checks, idempotent lookup and atomic chat persistence."""

import time

from fastapi import HTTPException
from sqlalchemy import select

from app.db.session import session_factory
from app.modules.auth.models import User
from app.modules.chat.models import Conversation, Message


def owner(session, username):
    user = session.scalar(select(User).where(User.username == username, User.enabled.is_(True)))
    if not user:
        raise HTTPException(401, "Дахин нэвтэрнэ үү.")
    return user


def owned(session, user, conversation_id):
    conv = session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.user_id == user.id
        )
    )
    if not conv:
        raise HTTPException(404, "Яриа олдсонгүй.")
    return conv


def previous(username, conversation_id, request_id, question):
    with session_factory()() as session:
        user = owner(session, username)
        if conversation_id:
            owned(session, user, conversation_id)
        message = session.scalar(
            select(Message).where(Message.request_id == request_id, Message.role == "user")
        )
        if not message:
            return None
        conv = owned(session, user, message.conversation_id)
        if message.content != question or (conversation_id and conv.id != conversation_id):
            raise HTTPException(409, "Хүсэлтийн ID өөр асуултад ашиглагдсан байна.")
        answer = session.scalar(
            select(Message).where(Message.request_id == request_id, Message.role == "assistant")
        )
        return {
            "conversation_id": str(conv.id),
            "answer": answer.content,
            "sources": answer.sources,
        }


def save_turn(username, conversation_id, request_id, question, result):
    with session_factory().begin() as session:
        user = owner(session, username)
        conv = (
            owned(session, user, conversation_id)
            if conversation_id
            else Conversation(user_id=user.id, title=question[:100])
        )
        session.add(conv)
        session.flush()
        now = time.time()
        conv.updated_at = now
        session.add_all(
            [
                Message(
                    conversation_id=conv.id,
                    request_id=request_id,
                    role="user",
                    content=question,
                    sources=[],
                    created_at=now,
                ),
                Message(
                    conversation_id=conv.id,
                    request_id=request_id,
                    role="assistant",
                    content=result["answer"],
                    sources=result["sources"],
                    created_at=now + 0.000001,
                ),
            ]
        )
        return {**result, "conversation_id": str(conv.id)}
