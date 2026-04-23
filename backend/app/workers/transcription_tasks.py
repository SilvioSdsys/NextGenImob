"""
Transcrição assíncrona de notas de voz (Whisper) — fila default.
"""
import asyncio
import logging

from sqlalchemy import select, update

from app.core.database import SessionLocal
from app.integrations.whisper import WhisperClient, WhisperTranscriptionError
from app.models.lead_interaction import LeadInteraction, TranscriptionStatusEnum
from app.services.storage_service import download_bytes
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(
    name="transcribe_audio",
    queue="default",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    acks_late=True,
)
def transcribe_audio(self, interaction_id: int) -> None:
    db = SessionLocal()
    try:
        interaction = db.execute(
            select(LeadInteraction).where(LeadInteraction.id == interaction_id)
        ).scalar_one_or_none()
        if not interaction:
            logger.warning("transcribe_audio: interaction %s não encontrada", interaction_id)
            return

        if interaction.transcription_status and interaction.transcription_status.value in (
            "completed",
            "done",
        ):
            logger.info("transcribe_audio: interaction %s já transcrita", interaction_id)
            return

        db.execute(
            update(LeadInteraction)
            .where(LeadInteraction.id == interaction_id)
            .values(transcription_status=TranscriptionStatusEnum.processing)
        )
        db.commit()

        s3_key = interaction.audio_url
        if not s3_key:
            logger.error("transcribe_audio: interaction %s sem audio_url", interaction_id)
            db.execute(
                update(LeadInteraction)
                .where(LeadInteraction.id == interaction_id)
                .values(transcription_status=TranscriptionStatusEnum.failed)
            )
            db.commit()
            return

        try:
            audio_bytes = download_bytes(s3_key)
        except Exception as e:
            logger.error("transcribe_audio: download falhou %s: %s", interaction_id, e)
            if self.request.retries < self.max_retries:
                db.rollback()
                raise self.retry(exc=e, countdown=30 * (2**self.request.retries)) from e
            db.execute(
                update(LeadInteraction)
                .where(LeadInteraction.id == interaction_id)
                .values(transcription_status=TranscriptionStatusEnum.failed)
            )
            db.commit()
            return

        content_type = "audio/m4a"
        if interaction.extra_metadata and isinstance(interaction.extra_metadata, dict):
            content_type = interaction.extra_metadata.get("audio_content_type") or content_type

        try:
            text = asyncio.run(WhisperClient().transcribe_bytes(audio_bytes, content_type))
        except WhisperTranscriptionError as e:
            if self.request.retries < self.max_retries:
                countdown = 30 * (2**self.request.retries)
                logger.warning(
                    "transcribe_audio: interaction %s tentativa %s — retry em %ss: %s",
                    interaction_id,
                    self.request.retries + 1,
                    countdown,
                    e,
                )
                db.rollback()
                raise self.retry(exc=e, countdown=countdown) from e
            logger.error(
                "transcribe_audio: interaction %s falhou após %s tentativas: %s",
                interaction_id,
                self.max_retries + 1,
                e,
            )
            db.execute(
                update(LeadInteraction)
                .where(LeadInteraction.id == interaction_id)
                .values(transcription_status=TranscriptionStatusEnum.failed)
            )
            db.commit()
            return

        db.execute(
            update(LeadInteraction)
            .where(LeadInteraction.id == interaction_id)
            .values(
                transcription_status=TranscriptionStatusEnum.completed,
                transcription_text=text,
            )
        )
        db.commit()
        logger.info("transcribe_audio: interaction %s OK", interaction_id)

        refreshed = db.execute(
            select(LeadInteraction).where(LeadInteraction.id == interaction_id)
        ).scalar_one_or_none()
        if refreshed and refreshed.transcription_text:
            try:
                from app.workers.ai_tasks import schedule_audit_attendance

                schedule_audit_attendance(
                    interaction_id,
                    int(refreshed.tenant_id),
                    int(refreshed.user_id),
                    countdown=5,
                )
            except Exception as exc:
                logger.debug("transcribe_audio: schedule audit_attendance falhou: %s", exc)
    finally:
        db.close()
