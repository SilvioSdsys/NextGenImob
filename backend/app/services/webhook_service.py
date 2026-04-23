"""
WebhookService: validação HMAC, cache tenant/development, deduplicação e processamento.
"""
import hashlib
import hmac
import json
import logging
import time
from typing import Optional

import redis
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.encryption import encrypt_value
from app.models.development import Development
from app.models.lead import Lead, LeadStageEnum
from app.models.tenant import Tenant
from app.models.roulette import RouletteConfig
from pydantic import ValidationError

from app.parsers import get_parser
from app.schemas.webhook import NormalizedLeadPayload, WebhookResponse

logger = logging.getLogger(__name__)

CACHE_TTL = 300  # 5 min
RATE_LIMIT_WINDOW = 60
RATE_LIMIT_MAX = 100


def _redis_client() -> redis.Redis:
    url = settings.REDIS_URL
    return redis.from_url(url, decode_responses=True)


class WebhookService:
    def __init__(self, db: Session):
        self.db = db

    def validate_hmac(
        self,
        raw_body: bytes,
        signature_header: str,
        webhook_secret: str,
    ) -> bool:
        """Comparação em tempo constante com hmac.compare_digest. Nunca lança exceção."""
        try:
            if not webhook_secret or not signature_header:
                return False
            expected = "sha256=" + hmac.new(
                webhook_secret.encode(),
                raw_body,
                hashlib.sha256,
            ).hexdigest()
            return hmac.compare_digest(expected, signature_header)
        except Exception:
            return False

    def get_webhook_secret(self, tenant_id: int) -> Optional[str]:
        """Busca WEBHOOK_SECRET do tenant. Cache Redis 5 min."""
        try:
            r = _redis_client()
            key = f"tenant:webhook_secret:{tenant_id}"
            cached = r.get(key)
            if cached is not None:
                return cached if cached else None
        except Exception:
            pass
        try:
            secret = self.db.execute(
                select(Tenant.webhook_secret).where(
                    Tenant.id == tenant_id,
                    Tenant.deleted_at.is_(None),
                )
            ).scalar_one_or_none()
            try:
                r = _redis_client()
                r.setex(key, CACHE_TTL, secret or "")
            except Exception:
                pass
            return secret
        except Exception:
            return None

    def get_tenant_from_development(self, development_id: int) -> Optional[tuple[int, Optional[str]]]:
        """
        Retorna (tenant_id, webhook_secret) para o development.
        Cache Redis 5 min. None se development não encontrado.
        """
        try:
            r = _redis_client()
            key = f"development:tenant:{development_id}"
            cached = r.get(key)
            if cached is not None:
                parts = cached.split(":", 1)
                if len(parts) == 2:
                    return int(parts[0]), parts[1] or None
                return None
        except Exception:
            pass
        try:
            row = self.db.execute(
                select(Development.tenant_id, Tenant.webhook_secret)
                .join(Tenant, Tenant.id == Development.tenant_id)
                .where(
                    Development.id == development_id,
                    Development.deleted_at.is_(None),
                    Tenant.deleted_at.is_(None),
                )
            ).first()
            if not row:
                return None
            tenant_id, secret = row[0], row[1]
            try:
                r = _redis_client()
                r.setex(key, CACHE_TTL, f"{tenant_id}:{secret or ''}")
            except Exception:
                pass
            return (tenant_id, secret)
        except Exception:
            return None

    def deduplicate_lead(
        self,
        tenant_id: int,
        phone_encrypted: Optional[str],
        email_encrypted: Optional[str],
        external_id: Optional[str],
    ) -> Optional[Lead]:
        """SELECT FOR UPDATE SKIP LOCKED. Retorna lead existente ou None."""
        try:
            conditions = []
            if phone_encrypted:
                conditions.append(
                    Lead.phone_encrypted.isnot(None) & (Lead.phone_encrypted == phone_encrypted)
                )
            if email_encrypted:
                conditions.append(
                    Lead.email_encrypted.isnot(None) & (Lead.email_encrypted == email_encrypted)
                )
            if external_id:
                conditions.append(
                    Lead.external_id.isnot(None) & (Lead.external_id == external_id)
                )
            if not conditions:
                return None
            q = (
                select(Lead)
                .where(
                    Lead.tenant_id == tenant_id,
                    Lead.deleted_at.is_(None),
                    or_(*conditions),
                )
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            lead = self.db.execute(q).scalar_one_or_none()
            return lead
        except Exception:
            return None

    def process_webhook(
        self,
        development_id: int,
        raw_body: bytes,
        signature_header: Optional[str],
        content_type: str,
        request_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> WebhookResponse:
        """
        Orquestra: tenant → HMAC → parse → normalizar → criptografar → dedup → criar ou duplicate.
        Retorna 200 silencioso se development não existe ou HMAC inválido.
        """
        start_time = time.perf_counter()
        # ① Tenant a partir do development
        tenant_info = self.get_tenant_from_development(development_id)
        if not tenant_info:
            logger.warning(
                "webhook_development_not_found",
                extra={"development_id": development_id},
            )
            return WebhookResponse(status="duplicate", lead_id=0)

        tenant_id, webhook_secret = tenant_info
        if not webhook_secret:
            logger.warning(
                "webhook_hmac_invalid",
                extra={"development_id": development_id, "reason": "no_secret"},
            )
            return WebhookResponse(status="duplicate", lead_id=0)

        # ② HMAC
        if not self.validate_hmac(raw_body, signature_header or "", webhook_secret):
            logger.warning(
                "webhook_hmac_invalid",
                extra={"development_id": development_id},
            )
            return WebhookResponse(status="duplicate", lead_id=0)

        # ③ Parse body (JSON ou XML)
        try:
            ct = (content_type or "").split(";")[0].strip().lower()
            if "xml" in ct:
                import xmltodict
                payload = xmltodict.parse(raw_body.decode("utf-8", errors="replace"))
                if isinstance(payload, dict) and len(payload) == 1:
                    payload = next(iter(payload.values()))
            else:
                payload = json.loads(raw_body.decode("utf-8"))
        except Exception as e:
            logger.warning("webhook_payload_parse_error", extra={"development_id": development_id, "error": str(e)})
            raise ValueError("invalid_payload")

        if not isinstance(payload, dict):
            raise ValueError("invalid_payload")

        # ④ Parser (pode levantar ValidationError se payload não tiver name/contato)
        parser = get_parser(payload)
        try:
            normalized = parser.parse(payload, development_id)
        except ValidationError as ve:
            for err in ve.errors():
                msg = str(err.get("msg", ""))
                if "contact_required" in msg or "email ou phone" in msg:
                    raise ValueError("contact_required")
                if "invalid_name" in msg:
                    raise ValueError("invalid_name")
            raise ValueError("validation_error")

        # ⑤ Validação (name + contato)
        if not normalized.name or len(normalized.name.strip()) < 2:
            raise ValueError("invalid_name")
        if not normalized.email and not normalized.phone:
            raise ValueError("contact_required")

        # ⑥ Criptografar
        email_enc = encrypt_value(normalized.email) if normalized.email else None
        phone_enc = encrypt_value(normalized.phone) if normalized.phone else None
        if not email_enc and not phone_enc:
            raise ValueError("contact_required")

        # ⑦ Deduplicação
        existing = self.deduplicate_lead(
            tenant_id=tenant_id,
            phone_encrypted=phone_enc,
            email_encrypted=email_enc,
            external_id=normalized.external_id,
        )
        if existing:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.info(
                "webhook_received",
                extra={
                    "development_id": development_id,
                    "source": normalized.source.value if hasattr(normalized.source, "value") else str(normalized.source),
                    "external_id": normalized.external_id,
                    "is_duplicate": True,
                    "duration_ms": duration_ms,
                },
            )
            return WebhookResponse(status="duplicate", lead_id=existing.id)

        # ⑧b Criar lead
        lead = Lead(
            tenant_id=tenant_id,
            name=normalized.name[:255],
            email_encrypted=email_enc,
            phone_encrypted=phone_enc,
            source=normalized.source,
            development_interest_id=development_id,
            stage=LeadStageEnum.new,
            owner_id=None,
            tags=normalized.tags,
            fgts=normalized.fgts,
            investor=normalized.investor,
            utm_source=normalized.utm_source,
            utm_medium=normalized.utm_medium,
            utm_campaign=normalized.utm_campaign,
            external_id=normalized.external_id,
        )
        self.db.add(lead)
        self.db.commit()
        self.db.refresh(lead)

        try:
            from app.services.lgpd_service import register_consent

            src = (
                normalized.source.value
                if hasattr(normalized.source, "value")
                else str(normalized.source)
            )
            register_consent(
                tenant_id=tenant_id,
                consent_type="lead_capture",
                source=f"webhook_{src}",
                db=self.db,
                lead_id=int(lead.id),
                ip_address=request_ip,
                user_agent=user_agent,
            )
        except Exception:
            logger.warning("lgpd_consent_register_failed", exc_info=True)

        try:
            from app.workers.ai_tasks import schedule_score_lead

            schedule_score_lead(int(lead.id), int(tenant_id), countdown=300)
        except Exception:
            pass

        # Roleta ativa? Disparar task (fire-and-forget)
        try:
            roulette = self.db.execute(
                select(RouletteConfig).where(
                    RouletteConfig.tenant_id == tenant_id,
                    RouletteConfig.development_id == development_id,
                    RouletteConfig.deleted_at.is_(None),
                    RouletteConfig.is_active == True,
                )
            ).scalar_one_or_none()
            if roulette:
                from app.workers.tasks import assign_lead_to_roulette
                assign_lead_to_roulette.delay(lead.id)
            else:
                from app.workers.tasks import notify_manager_no_roulette
                notify_manager_no_roulette.delay(lead.id)
        except Exception:
            pass

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        logger.info(
            "webhook_received",
            extra={
                "development_id": development_id,
                "source": normalized.source.value if hasattr(normalized.source, "value") else str(normalized.source),
                "external_id": normalized.external_id,
                "is_duplicate": False,
                "duration_ms": duration_ms,
            },
        )
        return WebhookResponse(status="created", lead_id=lead.id)
