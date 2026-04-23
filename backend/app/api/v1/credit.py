"""Router de análise de crédito (Serasa)."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import encrypt_value
from app.core.rbac import CurrentUser, get_db, require_permission
from app.models.credit_check import CreditCheck
from app.models.proposal import Proposal
from app.models.billing import CreditTypeEnum
from app.schemas.credit_check import CreditCheckCreate, CreditCheckResponse
from app.workers.contract_tasks import run_credit_check
from app.services.billing_service import debit_credits
from app.middleware.feature_access import require_feature, require_write_access

router = APIRouter(prefix="/credit", tags=["credit"])
logger = logging.getLogger(__name__)


@router.post("/check", response_model=CreditCheckResponse, status_code=202)
async def request_credit_check(
    body: CreditCheckCreate,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("digital_closing")),
    __: None = Depends(require_write_access()),
):
  """Solicita análise de crédito para o CPF do lead. Assíncrona."""
  result = await db.execute(
      select(Proposal).where(
          Proposal.id == body.proposal_id,
          Proposal.tenant_id == user.tenant_id,
      )
  )
  proposal = result.scalar_one_or_none()
  if not proposal:
      raise HTTPException(status_code=404, detail={"error": "proposal_not_found"})

  cpf_plain = "".join(c for c in body.cpf if c.isdigit())
  if len(cpf_plain) != 11:
      raise HTTPException(
          status_code=422,
          detail={"error": "invalid_cpf", "message": "CPF deve ter 11 dígitos."},
      )

  cpf_encrypted = encrypt_value(cpf_plain)
  if not cpf_encrypted:
      raise HTTPException(
          status_code=500,
          detail={"error": "encryption_failed"},
      )

  check = CreditCheck(
      tenant_id=user.tenant_id,
      lead_id=proposal.lead_id,
      proposal_id=body.proposal_id,
      cpf_encrypted=cpf_encrypted,
      status="pending",
      credits_consumed=5,
      created_by=user.user_id,
  )
  db.add(check)
  # Flush para obter check.id antes do débito.
  await db.flush()
  await db.refresh(check)

  ok = await debit_credits(
      tenant_id=user.tenant_id,
      credit_type=CreditTypeEnum.serasa,
      amount=check.credits_consumed,
      reference_type="credit_check",
      reference_id=check.id,
      description="Débito prévia para análise Serasa",
      user_id=user.user_id,
      db=db,
  )
  if not ok:
      raise HTTPException(
          status_code=402,
          detail={"error": "insufficient_credits", "credit_type": "serasa"},
      )

  await db.commit()
  await db.refresh(check)

  run_credit_check.delay(check.id)
  logger.info(
      "Credit check requested: id=%s, proposal=%s, tenant=%s",
      check.id,
      body.proposal_id,
      user.tenant_id,
  )
  return CreditCheckResponse.model_validate(check)


@router.get("/check", response_model=CreditCheckResponse)
async def get_latest_credit_check(
    proposal_id: int = Query(..., description="ID da proposta"),
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
  """Retorna a última análise de crédito da proposta."""
  result = await db.execute(
      select(CreditCheck).where(
          CreditCheck.proposal_id == proposal_id,
          CreditCheck.tenant_id == user.tenant_id,
          CreditCheck.deleted_at.is_(None),
      ).order_by(CreditCheck.created_at.desc()).limit(1)
  )
  check = result.scalar_one_or_none()
  if not check:
      raise HTTPException(
          status_code=404,
          detail={
              "error": "credit_check_not_found",
              "message": "Nenhuma análise de crédito encontrada para esta proposta.",
          },
      )
  return CreditCheckResponse.model_validate(check)


# CRÍTICO: registrar rota específica ANTES da rota com parâmetro {check_id}
@router.get(
    "/check/by-proposal/{proposal_id}",
    response_model=CreditCheckResponse | None,
    status_code=200,
)
async def get_latest_credit_check_for_proposal(
    proposal_id: int,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
    """
    Retorna o check de crédito mais recente de uma proposta.
    Retorna null se nenhum check foi solicitado ainda.
    """
    result = await db.execute(
        select(CreditCheck).where(
            CreditCheck.proposal_id == proposal_id,
            CreditCheck.tenant_id == user.tenant_id,
            CreditCheck.deleted_at.is_(None),
        ).order_by(CreditCheck.created_at.desc()).limit(1)
    )
    check = result.scalar_one_or_none()
    if not check:
        return None
    return CreditCheckResponse.model_validate(check)


@router.get("/check/{check_id}", response_model=CreditCheckResponse)
async def get_credit_check_by_id(
    check_id: int,
    user: CurrentUser = Depends(require_permission("proposals:read")),
    db: AsyncSession = Depends(get_db),
):
  """Retorna consulta de crédito por ID."""
  result = await db.execute(
      select(CreditCheck).where(
          CreditCheck.id == check_id,
          CreditCheck.tenant_id == user.tenant_id,
          CreditCheck.deleted_at.is_(None),
      )
  )
  check = result.scalar_one_or_none()
  if not check:
      raise HTTPException(
          status_code=404,
          detail={"error": "credit_check_not_found"},
      )
  return CreditCheckResponse.model_validate(check)

