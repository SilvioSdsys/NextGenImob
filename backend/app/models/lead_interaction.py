"""Modelo LeadInteraction (imutável — sem deleted_at)."""
import enum
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum as SQLEnum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class InteractionTypeEnum(str, enum.Enum):
    call = "call"
    whatsapp = "whatsapp"
    email = "email"
    visit = "visit"
    note = "note"
    audio_note = "audio_note"
    stage_change = "stage_change"
    system = "system"


# Valores no PG: pending, processing, done, failed (+ completed via migration)
class TranscriptionStatusEnum(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    done = "done"  # valor antigo no banco
    failed = "failed"


# Tipos ENUM do PostgreSQL (criados na migration 0001: interactionchannelenum, transcriptionstatusenum)
_CHANNEL_ENUM = SQLEnum(
    InteractionTypeEnum,
    name="interactionchannelenum",
    create_type=False,
)
_TRANSCRIPTION_ENUM = SQLEnum(
    TranscriptionStatusEnum,
    name="transcriptionstatusenum",
    create_type=False,
)


class LeadInteraction(Base):
    """Interações do lead — sem deleted_at (log imutável). Colunas DB: channel (=type), content (=body)."""
    __tablename__ = "lead_interactions"
    __table_args__ = ({"comment": "Interações do lead"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    lead_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    channel: Mapped[InteractionTypeEnum] = mapped_column(_CHANNEL_ENUM, nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    transcription_status: Mapped[TranscriptionStatusEnum | None] = mapped_column(_TRANSCRIPTION_ENUM, nullable=True)
    transcription_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_metadata: Mapped[dict | None] = mapped_column("metadata", JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
