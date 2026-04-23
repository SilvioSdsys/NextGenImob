"""Débito de créditos em sessão síncrona (Celery)."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.billing import CreditTransaction, CreditTypeEnum, CreditWallet


def debit_credits_sync(
    *,
    tenant_id: int,
    credit_type: CreditTypeEnum,
    amount: int,
    reference_type: str,
    reference_id: int,
    description: str,
    user_id: Optional[int],
    db: Session,
) -> bool:
    column_map = {
        CreditTypeEnum.whatsapp: CreditWallet.whatsapp_credits,
        CreditTypeEnum.serasa: CreditWallet.serasa_credits,
        CreditTypeEnum.signature: CreditWallet.signature_credits,
        CreditTypeEnum.ocr: CreditWallet.ocr_credits,
        CreditTypeEnum.ai: CreditWallet.ai_credits,
    }
    if credit_type not in column_map:
        raise ValueError(f"Tipo de crédito inválido: {credit_type}")

    col = column_map[credit_type]
    res = db.execute(select(CreditWallet).where(CreditWallet.tenant_id == tenant_id).with_for_update())
    wallet = res.scalar_one_or_none()
    if not wallet:
        raise ValueError(f"Tenant {tenant_id} sem CreditWallet")

    current_balance = getattr(wallet, col.key)
    if current_balance < amount:
        return False

    new_balance = current_balance - amount
    setattr(wallet, col.key, new_balance)

    tx = CreditTransaction(
        tenant_id=tenant_id,
        user_id=user_id,
        credit_type=credit_type,
        amount=-abs(amount),
        balance_after=new_balance,
        reference_type=reference_type,
        reference_id=reference_id,
        description=description,
    )
    db.add(tx)
    return True


def has_sufficient_credits_sync(
    db: Session,
    tenant_id: int,
    credit_type: CreditTypeEnum,
    amount: int,
) -> bool:
    """Verifica saldo sem bloquear carteira (uso antes de inferência ML em Celery)."""
    column_map = {
        CreditTypeEnum.whatsapp: CreditWallet.whatsapp_credits,
        CreditTypeEnum.serasa: CreditWallet.serasa_credits,
        CreditTypeEnum.signature: CreditWallet.signature_credits,
        CreditTypeEnum.ocr: CreditWallet.ocr_credits,
        CreditTypeEnum.ai: CreditWallet.ai_credits,
    }
    if credit_type not in column_map:
        raise ValueError(f"Tipo de crédito inválido: {credit_type}")
    col = column_map[credit_type]
    wallet = db.execute(select(CreditWallet).where(CreditWallet.tenant_id == tenant_id)).scalar_one_or_none()
    if not wallet:
        return False
    return int(getattr(wallet, col.key) or 0) >= amount
