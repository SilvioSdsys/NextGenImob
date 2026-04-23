"""
Geração de contrato PDF: pré-condições, template, LibreOffice/reportlab, S3.
"""
import hashlib
import logging
import os
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.credit_check import CreditCheck
from app.services.storage_service import upload_bytes as storage_upload_bytes
from app.models.development import Development
from app.models.document import Document
from app.models.proposal import Proposal, ProposalStatusEnum
from app.models.unit import Unit

logger = logging.getLogger(__name__)


async def validate_contract_preconditions(
    proposal_id: int,
    tenant_id: int,
    user_permissions: list[str],
    db: AsyncSession,
):
    """
    Valida pré-condições para gerar contrato.
    Retorna (proposal, unit, development, docs) ou levanta HTTPException.
    """
    result = await db.execute(
        select(Proposal).where(
            Proposal.id == proposal_id,
            Proposal.tenant_id == tenant_id,
            Proposal.deleted_at.is_(None),
        )
    )
    proposal = result.scalar_one_or_none()
    if not proposal:
        raise HTTPException(status_code=404, detail={"error": "proposal_not_found"})

    if proposal.status != ProposalStatusEnum.approved:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "proposal_not_approved",
                "current_status": proposal.status.value,
                "message": "A proposta precisa estar aprovada antes de gerar o contrato.",
            },
        )

    docs_result = await db.execute(
        select(Document).where(
            Document.proposal_id == proposal_id,
            Document.tenant_id == tenant_id,
            Document.deleted_at.is_(None),
        )
    )
    docs = docs_result.scalars().all()
    if not docs:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "no_documents",
                "message": "Nenhum documento encontrado para esta proposta.",
            },
        )
    pending_docs = [d for d in docs if d.status != "validated"]
    if pending_docs:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "documents_not_validated",
                "pending_count": len(pending_docs),
                "pending_types": [d.type for d in pending_docs],
                "message": f"{len(pending_docs)} documento(s) ainda não validado(s).",
            },
        )

    credit_result = await db.execute(
        select(CreditCheck).where(
            CreditCheck.proposal_id == proposal_id,
            CreditCheck.tenant_id == tenant_id,
            CreditCheck.status == "done",
            CreditCheck.deleted_at.is_(None),
        ).order_by(CreditCheck.created_at.desc()).limit(1)
    )
    credit = credit_result.scalars().first()
    if credit and credit.risk_label in ("high", "very_high"):
        is_admin = "billing:manage" in user_permissions
        if not is_admin:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "credit_risk_blocked",
                    "risk_label": credit.risk_label,
                    "score": credit.score,
                    "message": (
                        f"Score de crédito {credit.risk_label} ({credit.score}). "
                        "Geração de contrato bloqueada. Contate o administrador."
                    ),
                },
            )

    unit_result = await db.execute(
        select(Unit).where(Unit.id == proposal.unit_id, Unit.tenant_id == tenant_id)
    )
    unit = unit_result.scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail={"error": "unit_not_found"})

    dev_result = await db.execute(
        select(Development).where(
            Development.id == unit.development_id,
            Development.tenant_id == tenant_id,
        )
    )
    development = dev_result.scalar_one_or_none()
    if not development:
        raise HTTPException(status_code=404, detail={"error": "development_not_found"})

    return proposal, unit, development, docs


def _brl(v) -> str:
    return f"R$ {float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def generate_contract_pdf(
    proposal: Proposal,
    unit: Unit,
    development: Development,
    lead_name: str,
    lead_email: str,
    tenant_name: str,
    template_docx_bytes: bytes | None = None,
) -> bytes:
    """Gera PDF do contrato (python-docx + LibreOffice ou reportlab fallback)."""
    from docx import Document as DocxDocument
    import io

    unit_type_str = unit.type.value if hasattr(unit.type, "value") else str(unit.type)
    data = {
        "{{LEAD_NAME}}": lead_name.upper(),
        "{{LEAD_EMAIL}}": lead_email,
        "{{LEAD_CPF}}": "***.***.***-**",
        "{{UNIT_NUMBER}}": unit.unit_number,
        "{{UNIT_FLOOR}}": f"{unit.floor}º andar",
        "{{UNIT_TYPE}}": unit_type_str.upper(),
        "{{UNIT_AREA}}": f"{float(unit.area_m2)} m²",
        "{{DEVELOPMENT_NAME}}": development.name,
        "{{DEVELOPMENT_ADDRESS}}": development.address,
        "{{TOTAL_VALUE}}": _brl(proposal.total_value),
        "{{ENTRY_VALUE}}": _brl(proposal.entry_value),
        "{{ENTRY_PERCENT}}": f"{proposal.entry_percent}%",
        "{{MONTHLY_INSTALLMENTS}}": str(proposal.monthly_installments),
        "{{MONTHLY_VALUE}}": _brl(proposal.monthly_value),
        "{{CONTRACT_DATE}}": datetime.now().strftime("%d/%m/%Y"),
        "{{TENANT_NAME}}": tenant_name,
    }

    if template_docx_bytes:
        doc = DocxDocument(io.BytesIO(template_docx_bytes))
        for paragraph in doc.paragraphs:
            for placeholder, value in data.items():
                if placeholder in paragraph.text:
                    for run in paragraph.runs:
                        run.text = run.text.replace(placeholder, str(value))
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        for placeholder, value in data.items():
                            if placeholder in paragraph.text:
                                for run in paragraph.runs:
                                    run.text = run.text.replace(placeholder, str(value))
    else:
        doc = DocxDocument()
        doc.add_heading("CONTRATO DE COMPRA E VENDA DE IMÓVEL", 0)
        doc.add_paragraph(f"Data: {data['{{CONTRACT_DATE}}']}")
        doc.add_paragraph("")
        doc.add_heading("PARTES", 1)
        doc.add_paragraph(f"VENDEDOR: {data['{{TENANT_NAME}}']}")
        doc.add_paragraph(f"COMPRADOR: {data['{{LEAD_NAME}}']}")
        doc.add_paragraph(f"E-mail: {data['{{LEAD_EMAIL}}']}")
        doc.add_paragraph("")
        doc.add_heading("IMÓVEL", 1)
        doc.add_paragraph(f"Empreendimento: {data['{{DEVELOPMENT_NAME}}']}")
        doc.add_paragraph(f"Endereço: {data['{{DEVELOPMENT_ADDRESS}}']}")
        doc.add_paragraph(f"Unidade: {data['{{UNIT_NUMBER}}']} — {data['{{UNIT_FLOOR}}']}")
        doc.add_paragraph(f"Tipo: {data['{{UNIT_TYPE}}']} — {data['{{UNIT_AREA}}']}")
        doc.add_paragraph("")
        doc.add_heading("CONDIÇÕES FINANCEIRAS", 1)
        doc.add_paragraph(f"Valor Total: {data['{{TOTAL_VALUE}}']}")
        doc.add_paragraph(f"Entrada ({data['{{ENTRY_PERCENT}}']}): {data['{{ENTRY_VALUE}}']}")
        doc.add_paragraph(
            f"Parcelas: {data['{{MONTHLY_INSTALLMENTS}}']}x de {data['{{MONTHLY_VALUE}}']}"
        )
        doc.add_paragraph("")
        doc.add_paragraph(
            "Este contrato é celebrado entre as partes identificadas acima."
        )
        doc.add_paragraph("")
        doc.add_paragraph("_" * 50 + "          " + "_" * 50)
        doc.add_paragraph(
            data["{{TENANT_NAME}}"].ljust(50) + "COMPRADOR".rjust(50)
        )

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        doc.save(tmp.name)
        docx_path = tmp.name
    try:
        pdf_bytes = _convert_docx_to_pdf(docx_path)
    finally:
        os.unlink(docx_path)
    return pdf_bytes


def _convert_docx_to_pdf(docx_path: str) -> bytes:
    """Converte .docx para .pdf via LibreOffice ou reportlab."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        try:
            subprocess.run(
                [
                    "libreoffice",
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    tmp_dir,
                    docx_path,
                ],
                capture_output=True,
                timeout=60,
                check=True,
            )
            pdf_name = Path(docx_path).stem + ".pdf"
            pdf_path = Path(tmp_dir) / pdf_name
            return pdf_path.read_bytes()
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
            logger.warning("LibreOffice not available — falling back to reportlab")
            return _generate_pdf_reportlab(docx_path)


def _generate_pdf_reportlab(docx_path: str) -> bytes:
    """Fallback PDF via reportlab."""
    try:
        from reportlab.pdfgen import canvas
        from reportlab.lib.pagesizes import A4
        import io
        buffer = io.BytesIO()
        c = canvas.Canvas(buffer, pagesize=A4)
        c.setFont("Helvetica-Bold", 16)
        c.drawString(50, 780, "CONTRATO DE COMPRA E VENDA")
        c.setFont("Helvetica", 12)
        c.drawString(50, 740, f"Arquivo: {Path(docx_path).name}")
        c.drawString(50, 720, "Documento gerado em modo de desenvolvimento.")
        c.save()
        return buffer.getvalue()
    except ImportError:
        logger.error("Neither LibreOffice nor reportlab available")
        return b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]>>endobj\nxref\n0 4\n0000000000 65535 f\n0000000009 00000 n\n0000000058 00000 n\n0000000115 00000 n\ntrailer<</Size 4/Root 1 0 R>>\nstartxref\n190\n%%EOF"


def upload_contract_to_s3(
    pdf_bytes: bytes,
    tenant_id: int,
    contract_id: int,
) -> tuple[str, str]:
    """Upload PDF para S3 ou storage local. Retorna (s3_key, pdf_hash)."""
    pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()
    s3_key = f"contracts/{tenant_id}/{contract_id}/contract.pdf"
    storage_upload_bytes(s3_key, pdf_bytes, content_type="application/pdf")
    return s3_key, pdf_hash
