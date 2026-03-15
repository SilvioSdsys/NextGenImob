"""Parser genérico (fallback) para formulários e payloads não reconhecidos."""
from typing import Any, Optional

from app.models.lead import LeadSourceEnum
from app.schemas.webhook import NormalizedLeadPayload
from app.parsers.base import BaseParser

FIELD_ALIASES = {
    "name": ["name", "nome", "full_name", "nome_completo", "cliente", "contact_name"],
    "email": ["email", "e_mail", "email_address", "correio", "e-mail"],
    "phone": [
        "phone", "telefone", "celular", "tel", "fone", "mobile",
        "whatsapp", "numero", "phone_number", "telefone_celular",
    ],
    "fgts": ["fgts", "possui_fgts", "usa_fgts", "fgts_disponivel"],
    "investor": ["investidor", "investor", "e_investidor"],
    "utm_source": ["utm_source", "utmsource", "fonte"],
    "utm_medium": ["utm_medium", "utmmedium", "midia"],
    "utm_campaign": ["utm_campaign", "utmcampaign", "campanha"],
}

_FGTS_TRUE = {"sim", "s", "1", "true", "yes"}


def _find_value(payload: dict, aliases: list[str]) -> Optional[Any]:
    if not isinstance(payload, dict):
        return None
    payload_lower = {str(k).strip().lower(): (k, v) for k, v in payload.items()}
    for alias in aliases:
        key = alias.strip().lower()
        if key in payload_lower:
            _, v = payload_lower[key]
            if v is not None and str(v).strip() != "":
                return v
    for k, v in payload.items():
        if isinstance(v, dict):
            found = _find_value(v, aliases)
            if found is not None:
                return found
    return None


class GenericParser(BaseParser):
    source = LeadSourceEnum.manual

    def can_parse(self, payload: dict) -> bool:
        return True

    def parse(self, payload: dict, development_id: int) -> NormalizedLeadPayload:
        try:
            name_raw = _find_value(payload, FIELD_ALIASES["name"])
            name = (str(name_raw).strip() if name_raw else "") or "Lead"
            if len(name) > 255:
                name = name[:255]
            email_raw = _find_value(payload, FIELD_ALIASES["email"])
            email = self.normalize_email(str(email_raw) if email_raw else None)
            phone_raw = _find_value(payload, FIELD_ALIASES["phone"])
            phone = self.normalize_phone(str(phone_raw) if phone_raw else None)
            fgts_raw = _find_value(payload, FIELD_ALIASES["fgts"])
            fgts = str(fgts_raw).strip().lower() in _FGTS_TRUE if fgts_raw else False
            inv_raw = _find_value(payload, FIELD_ALIASES["investor"])
            investor = str(inv_raw).strip().lower() in _FGTS_TRUE if inv_raw else False
            utm_source = _find_value(payload, FIELD_ALIASES["utm_source"])
            utm_medium = _find_value(payload, FIELD_ALIASES["utm_medium"])
            utm_campaign = _find_value(payload, FIELD_ALIASES["utm_campaign"])
            return NormalizedLeadPayload(
                name=name,
                email=email,
                phone=phone,
                source=self.source,
                external_id=None,
                development_id=development_id,
                tags=[],
                fgts=fgts,
                investor=investor,
                utm_source=str(utm_source).strip() if utm_source else None,
                utm_medium=str(utm_medium).strip() if utm_medium else None,
                utm_campaign=str(utm_campaign).strip() if utm_campaign else None,
                raw_payload=payload,
            )
        except Exception:
            return NormalizedLeadPayload(
                name="Lead",
                source=self.source,
                development_id=development_id,
                raw_payload=payload,
            )
