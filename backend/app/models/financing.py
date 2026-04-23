"""Financiamento bancário (Caixa/CEF — arquitetura com modo mock)."""

from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BaseModel


class FinancingModalityEnum(str, enum.Enum):
    fgts_poupanca = "fgts_poupanca"
    fgts_direto = "fgts_direto"
    carta_credito = "carta_credito"
    direto_caixa = "direto_caixa"
    outros = "outros"


class FinancingStatusEnum(str, enum.Enum):
    nao_iniciado = "nao_iniciado"
    documentacao = "documentacao"
    analise_banco = "analise_banco"
    complementacao = "complementacao"
    aprovado = "aprovado"
    aprovado_parcial = "aprovado_parcial"
    reprovado = "reprovado"
    contrato_banco = "contrato_banco"
    liberado = "liberado"
    cancelado = "cancelado"


class FinancingDocTypeEnum(str, enum.Enum):
    rg = "rg"
    cpf = "cpf"
    comprovante_renda = "comprovante_renda"
    imposto_renda = "imposto_renda"
    extrato_fgts = "extrato_fgts"
    extrato_bancario = "extrato_bancario"
    comprovante_estado_civil = "comprovante_estado_civil"
    certidao_nascimento = "certidao_nascimento"
    contrato_social = "contrato_social"
    outros = "outros"


def _enum_values(e: type[enum.Enum]) -> list[str]:
    return [x.value for x in e]


_mod = SAEnum(
    FinancingModalityEnum,
    name="financing_modality_enum",
    values_callable=_enum_values,
    create_type=False,
)
_st = SAEnum(
    FinancingStatusEnum,
    name="financing_status_enum",
    values_callable=_enum_values,
    create_type=False,
)
_doc = SAEnum(
    FinancingDocTypeEnum,
    name="financing_doc_type_enum",
    values_callable=_enum_values,
    create_type=False,
)


class FinancingProcess(BaseModel):
    __tablename__ = "financing_processes"
    __table_args__ = ({"comment": "Processo de financiamento por cliente"},)

    customer_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    modality: Mapped[FinancingModalityEnum] = mapped_column(
        _mod,
        nullable=False,
        default=FinancingModalityEnum.fgts_poupanca,
    )
    status: Mapped[FinancingStatusEnum] = mapped_column(
        _st,
        nullable=False,
        default=FinancingStatusEnum.nao_iniciado,
    )
    bank_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    bank_process_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    requested_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    approved_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    interest_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 4), nullable=True)
    term_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fgts_balance: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    fgts_queried_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    bank_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    responsible_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    submitted_to_bank_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    bank_approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    credit_released_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class FinancingDocument(BaseModel):
    """Documento da esteira de financiamento (separado do checklist de contrato)."""

    __tablename__ = "financing_documents"
    __table_args__ = ({"comment": "Documentos exigidos no financiamento"},)

    process_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("financing_processes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    doc_type: Mapped[FinancingDocTypeEnum] = mapped_column(_doc, nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    s3_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    upload_token: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, unique=True)
    upload_token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    validated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    validated_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


class FinancingTimeline(Base):
    """Timeline append-only do financiamento."""

    __tablename__ = "financing_timeline"
    __table_args__ = ({"comment": "Eventos imutáveis — financiamento"},)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    process_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("financing_processes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    event_metadata: Mapped[Optional[dict[str, Any]]] = mapped_column("event_metadata", JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
