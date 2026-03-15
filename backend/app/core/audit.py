"""Gravação de registros imutáveis em audit_logs_imob."""
import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog

logger = logging.getLogger(__name__)


async def audit_log(
    action: str,
    tenant_id: int,
    db: AsyncSession,
    *,
    user_id: int | None = None,
    lead_id: int | None = None,
    result: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """
    Grava um registro imutável em audit_logs_imob.
    Nunca lança exceção — erros de auditoria são logados mas não
    interrompem o fluxo principal.
    """
    try:
        log = AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            result=result,
            lead_id=lead_id,
            ip_address=ip_address,
            user_agent=user_agent,
            extra=extra,
        )
        db.add(log)
        await db.flush()
    except Exception as e:
        logger.error(
            "audit_log_failed",
            extra={"action": action, "error": str(e)},
            exc_info=True,
        )
