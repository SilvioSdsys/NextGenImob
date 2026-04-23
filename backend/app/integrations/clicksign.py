"""
Cliente Clicksign API v1. Modo mock quando CLICKSIGN_API_KEY vazio.
"""
import base64
import hashlib
import hmac as hmac_module
import logging
import uuid

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

CLICKSIGN_BASE_URL = "https://sandbox.clicksign.com"


class ClicksignClient:
    def __init__(self) -> None:
        self.api_key = settings.CLICKSIGN_API_KEY
        self.base_url = settings.CLICKSIGN_BASE_URL or CLICKSIGN_BASE_URL
        self.is_mock = not bool(self.api_key)

    def create_envelope(
        self,
        pdf_bytes: bytes,
        pdf_filename: str,
        signatories: list[dict],
        message: str = "",
        deadline_at: str | None = None,
    ) -> dict:
        """
        Cria envelope no Clicksign com PDF e signatários.
        Retorno: {envelope_id, document_key, signatories: [{...sig, key}]}
        """
        if self.is_mock:
            return self._mock_create_envelope(pdf_filename, signatories)

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        doc_payload = {
            "document": {
                "path": f"/{pdf_filename}",
                "content_base64": base64.b64encode(pdf_bytes).decode(),
            }
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                f"{self.base_url}/api/v1/documents",
                json=doc_payload,
                headers=headers,
            )
            resp.raise_for_status()
            document_key = resp.json()["document"]["key"]

            list_payload = {
                "list": {
                    "document_keys": [document_key],
                    "due_date": deadline_at,
                    "message": message or "Por favor, assine o contrato de compra e venda.",
                }
            }
            resp = client.post(
                f"{self.base_url}/api/v1/lists",
                json=list_payload,
                headers=headers,
            )
            resp.raise_for_status()
            list_key = resp.json()["list"]["key"]

            signer_keys = []
            for sig in signatories:
                cpf_digits = sig.get("cpf_digits", "") or "".join(
                    c for c in sig.get("cpf", "") if c.isdigit()
                )
                signer_payload = {
                    "signer": {
                        "name": sig["name"],
                        "email": sig["email"],
                        "documentation": cpf_digits,
                        "auth_type": "email",
                        "sign_as": "sign",
                    }
                }
                resp = client.post(
                    f"{self.base_url}/api/v1/lists/{list_key}/signers",
                    json=signer_payload,
                    headers=headers,
                )
                resp.raise_for_status()
                signer_keys.append({**sig, "key": resp.json()["signer"]["key"]})

            resp = client.post(
                f"{self.base_url}/api/v1/lists/{list_key}/close",
                headers=headers,
            )
            resp.raise_for_status()

        logger.info(
            "Clicksign envelope created: %s, signatories=%s",
            list_key,
            len(signatories),
        )
        return {
            "envelope_id": list_key,
            "document_key": document_key,
            "signatories": signer_keys,
        }

    def get_envelope_status(self, envelope_id: str) -> dict:
        """Retorna status do envelope para polling."""
        if self.is_mock:
            return {"status": "running", "signatories": []}

        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(
                f"{self.base_url}/api/v1/lists/{envelope_id}",
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()["list"]
            return {
                "status": data.get("status", "running"),
                "signatories": [
                    {
                        "key": s["key"],
                        "signed": s.get("signed", False),
                        "signed_at": s.get("signed_at"),
                    }
                    for s in data.get("signers", [])
                ],
            }

    def _mock_create_envelope(
        self, pdf_filename: str, signatories: list[dict]
    ) -> dict:
        envelope_id = f"mock-envelope-{uuid.uuid4().hex[:8]}"
        logger.info("[MOCK Clicksign] Envelope created: %s", envelope_id)
        return {
            "envelope_id": envelope_id,
            "document_key": f"mock-doc-{uuid.uuid4().hex[:8]}",
            "signatories": [
                {**sig, "key": f"mock-signer-{uuid.uuid4().hex[:6]}"}
                for sig in signatories
            ],
        }


def validate_clicksign_hmac(payload_bytes: bytes, received_hmac: str) -> bool:
    """Valida HMAC do webhook Clicksign. Retorna False em erro."""
    if not settings.CLICKSIGN_WEBHOOK_SECRET:
        logger.warning(
            "CLICKSIGN_WEBHOOK_SECRET not configured — accepting webhook"
        )
        return True
    try:
        expected = hmac_module.new(
            settings.CLICKSIGN_WEBHOOK_SECRET.encode(),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()
        return hmac_module.compare_digest(expected, received_hmac)
    except Exception as e:
        logger.error("Clicksign HMAC validation error: %s", e)
        return False
