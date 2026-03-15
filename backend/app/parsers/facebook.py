"""Parser para payload Facebook Lead Ads / Instagram (Meta)."""
from typing import Any

from app.models.lead import LeadSourceEnum
from app.schemas.webhook import NormalizedLeadPayload
from app.parsers.base import BaseParser

_FGTS_TRUE = {"sim", "s", "1", "true", "yes", "possui"}


def _field_value(field_data: list, *names: str) -> Any:
    for item in field_data:
        if not isinstance(item, dict):
            continue
        n = (item.get("name") or "").strip().lower()
        for alias in names:
            if n == alias.lower():
                vals = item.get("values") or []
                return vals[0] if vals else None
    return None


class FacebookParser(BaseParser):
    source = LeadSourceEnum.facebook

    def can_parse(self, payload: dict) -> bool:
        return "field_data" in payload and isinstance(payload.get("field_data"), list)

    def parse(self, payload: dict, development_id: int) -> NormalizedLeadPayload:
        try:
            field_data = payload.get("field_data") or []
            name = _field_value(field_data, "full_name", "nome", "name") or ""
            email = self.normalize_email(_field_value(field_data, "email", "e_mail", "email_address"))
            phone_raw = _field_value(field_data, "phone_number", "phone", "telefone", "celular", "tel")
            phone = self.normalize_phone(phone_raw) if phone_raw else None
            fgts_raw = _field_value(field_data, "possui_fgts", "fgts")
            fgts = str(fgts_raw).strip().lower() in _FGTS_TRUE if fgts_raw else False
            inv_raw = _field_value(field_data, "investidor", "investor")
            investor = str(inv_raw).strip().lower() in _FGTS_TRUE if inv_raw else False
            utm_source = _field_value(field_data, "utm_source")
            utm_medium = _field_value(field_data, "utm_medium")
            utm_campaign = _field_value(field_data, "utm_campaign")
            external_id = payload.get("leadgen_id")
            if isinstance(external_id, (int, float)):
                external_id = str(int(external_id))
            name = (name or "").strip() or "Lead"
            if len(name) > 255:
                name = name[:255]
            return NormalizedLeadPayload(
                name=name,
                email=email,
                phone=phone,
                source=self.source,
                external_id=external_id,
                development_id=development_id,
                tags=[],
                fgts=fgts,
                investor=investor,
                utm_source=utm_source,
                utm_medium=utm_medium,
                utm_campaign=utm_campaign,
                raw_payload=payload,
            )
        except Exception:
            return NormalizedLeadPayload(
                name="Lead",
                email="noreply@webhook.invalid",
                source=self.source,
                development_id=development_id,
                raw_payload=payload,
            )
