"""Parser base abstrato para payloads de webhook."""
from abc import ABC, abstractmethod
import re
from typing import Optional

import phonenumbers

from app.models.lead import LeadSourceEnum
from app.schemas.webhook import NormalizedLeadPayload


class BaseParser(ABC):
    """
    Cada parser recebe o payload bruto (dict) e retorna NormalizedLeadPayload.
    Deve ser tolerante a falhas: campos ausentes → None, nunca lançar exceção.
    """
    source: LeadSourceEnum

    @abstractmethod
    def can_parse(self, payload: dict) -> bool:
        """Retorna True se este parser reconhece o formato do payload."""
        ...

    @abstractmethod
    def parse(self, payload: dict, development_id: int) -> NormalizedLeadPayload:
        """Normaliza o payload. Nunca lança exceção — use try/except internamente."""
        ...

    def normalize_phone(self, raw: Optional[str]) -> Optional[str]:
        """
        Normaliza telefone para E.164 assumindo Brasil (+55).
        Retornar None se não conseguir normalizar (não lançar erro).
        """
        if not raw or not isinstance(raw, str):
            return None
        raw = re.sub(r"[\s\-\(\)\.]", "", raw.strip())
        if not raw:
            return None
        try:
            parsed = phonenumbers.parse(raw, "BR")
            if phonenumbers.is_valid_number(parsed):
                return phonenumbers.format_number(
                    parsed, phonenumbers.PhoneNumberFormat.E164
                )
        except Exception:
            pass
        return None

    def normalize_email(self, raw: Optional[str]) -> Optional[str]:
        """Lowercase + strip. Retornar None se formato inválido."""
        if not raw or not isinstance(raw, str):
            return None
        v = raw.strip().lower()
        if not v or "@" not in v or len(v) < 5:
            return None
        return v
