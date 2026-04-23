"""Integração Z-API WhatsApp para mensagem de boas-vindas ao lead."""
import logging
import urllib.parse

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _base_url() -> str:
    return f"https://api.z-api.io/instances/{settings.ZAPI_INSTANCE_ID}/token/{settings.ZAPI_TOKEN}"


class ZAPIService:
    def send_text(self, phone_e164: str, message: str) -> bool:
        """Envia mensagem de texto ao número via Z-API. phone_e164 ex.: +5511999994532."""
        phone_zapi = (phone_e164 or "").lstrip("+").replace(" ", "")
        if not phone_zapi:
            return False
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(
                    f"{_base_url()}/send-text",
                    json={"phone": phone_zapi, "message": message},
                )
                resp.raise_for_status()
                return True
        except Exception as e:
            logger.warning("zapi_send_text_failed", extra={"error": str(e)})
            return False

    def send_welcome_message(
        self,
        phone_e164: str,
        lead_name: str,
        broker_name: str,
        immobiliary_name: str = "Imobiliária",
    ) -> bool:
        """
        Envia mensagem de boas-vindas ao lead via WhatsApp quando corretor aceita.
        phone_e164: ex. +5511999994532 (o + é removido antes de enviar).
        """
        phone_zapi = phone_e164.lstrip("+") if phone_e164 else ""
        if not phone_zapi:
            return False
        message = (
            f"Olá {lead_name}! 👋 Aqui é o {broker_name} da {immobiliary_name}. "
            "Vi seu interesse no nosso empreendimento e adoraria te ajudar. Posso falar agora?"
        )
        try:
            with httpx.Client(timeout=8.0) as client:
                resp = client.post(
                    f"{_base_url()}/send-text",
                    json={"phone": phone_zapi, "message": message},
                )
                resp.raise_for_status()
                return True
        except Exception as e:
            logger.warning("zapi_send_welcome_failed", extra={"error": str(e)})
            return False

    def get_whatsapp_link(self, phone_e164: str, pre_filled_message: str) -> str:
        """Gera link wa.me pré-preenchido."""
        phone_zapi = (phone_e164 or "").lstrip("+").replace(" ", "")
        if not phone_zapi:
            return ""
        text = urllib.parse.quote(pre_filled_message or "")
        return f"https://wa.me/{phone_zapi}?text={text}"
