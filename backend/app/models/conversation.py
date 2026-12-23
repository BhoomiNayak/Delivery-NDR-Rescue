from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import String, Boolean, ForeignKey, DateTime, Text, JSON, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    ndr_event_id: Mapped[str] = mapped_column(String(36), ForeignKey("ndr_events.id"), nullable=False, index=True)
    awb: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # State machine
    state: Mapped[str] = mapped_column(String(32), default="contacted")
    # contacted | collecting | validating | awaiting_confirmation | applying
    # | verified | waiting_reconciliation | human_owned | closed | opted_out
    language: Mapped[str] = mapped_column(String(16), default="en")
    # Control owner
    owner: Mapped[str] = mapped_column(String(16), default="bot")  # bot | human
    owner_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"))
    # Proposal revision counter — incremented on every invalidation
    proposal_revision: Mapped[int] = mapped_column(Integer, default=0)
    # Customer link token (opaque, unguessable)
    customer_token: Mapped[str] = mapped_column(String(64), unique=True, index=True, default=_uuid)
    # Eval isolation flag
    is_eval: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages: Mapped[list[Message]] = relationship("Message", back_populates="conversation", order_by="Message.seq")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    conversation_id: Mapped[str] = mapped_column(String(36), ForeignKey("conversations.id"), nullable=False, index=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    sender: Mapped[str] = mapped_column(String(16))  # bot | customer | system | human_agent
    # Text stored as-is (server-side, never forwarded to model in raw form)
    text_enc: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    conversation: Mapped[Conversation] = relationship("Conversation", back_populates="messages")
