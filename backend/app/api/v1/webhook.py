"""
Router do webhook de leads: POST /leads/webhook/{development_id}.
Endpoint público (sem JWT), protegido por HMAC e rate limit.
"""

# TODO: Vol. 6, Seção 3.4 — complementar com slowapi (ex.: 100 req/min por development_id)
# além do rate limit Redis atual, se necessário para edge cases.

import asyncio
import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.database import get_sync_db
from app.core.rate_limit import check_rate_limit
from app.schemas.webhook import WebhookResponse
from app.services.webhook_service import WebhookService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/leads", tags=["webhook"])


def get_webhook_service(db: Session = Depends(get_sync_db)) -> WebhookService:
    return WebhookService(db)


@router.post(
    "/webhook/{development_id}",
    status_code=201,
    summary="Webhook de entrada de leads externos",
    description="Endpoint público protegido por HMAC. Suporta Facebook Lead Ads, "
                "VivaReal, Zap Imóveis, OLX e formulários genéricos.",
)
async def receive_webhook(
    development_id: int,
    request: Request,
    db: Session = Depends(get_sync_db),
    service: WebhookService = Depends(get_webhook_service),
    _: None = Depends(check_rate_limit),
):
    """
    Lê o body como bytes antes de qualquer parsing (HMAC é calculado sobre o body bruto).
    Content-Type: application/json, application/xml ou text/xml.
    """
    raw_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256", "")
    content_type = request.headers.get("content-type", "application/json") or "application/json"
    client_host = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")

    try:
        result = await asyncio.to_thread(
            service.process_webhook,
            development_id=development_id,
            raw_body=raw_body,
            signature_header=signature,
            content_type=content_type,
            request_ip=client_host,
            user_agent=user_agent,
        )
    except ValidationError as ve:
        errors = ve.errors()
        for err in errors:
            msg = err.get("msg", "") or ""
            if "contact_required" in msg or "email ou phone" in msg:
                return JSONResponse(status_code=422, content={"error": "contact_required"})
            if "invalid_name" in msg or "name" in str(err.get("ctx", "")):
                return JSONResponse(status_code=422, content={"error": "invalid_name"})
        return JSONResponse(status_code=422, content={"error": "validation_error"})
    except ValueError as e:
        err = str(e)
        if err == "invalid_name":
            return JSONResponse(status_code=422, content={"error": "invalid_name"})
        if err == "contact_required":
            return JSONResponse(status_code=422, content={"error": "contact_required"})
        if err in ("invalid_payload",):
            return JSONResponse(status_code=422, content={"error": err})
        return JSONResponse(status_code=422, content={"error": "validation_error"})
    except Exception:
        logger.exception("webhook_process_error")
        return JSONResponse(status_code=503, content={"error": "service_unavailable"})

    status_code = 201 if result.status == "created" else 200
    return JSONResponse(content=result.model_dump(), status_code=status_code)
