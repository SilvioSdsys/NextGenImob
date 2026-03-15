"""Parser para payload OLX (JSON ou XML convertido para dict)."""
from app.models.lead import LeadSourceEnum
from app.schemas.webhook import NormalizedLeadPayload
from app.parsers.base import BaseParser


class OLXParser(BaseParser):
    source = LeadSourceEnum.olx

    def can_parse(self, payload: dict) -> bool:
        return "buyer" in payload or "ad_id" in payload

    def parse(self, payload: dict, development_id: int) -> NormalizedLeadPayload:
        try:
            buyer = payload.get("buyer") or {}
            name = (buyer.get("name") or "").strip() or "Lead"
            email = self.normalize_email(buyer.get("email"))
            phone = self.normalize_phone(buyer.get("phone"))
            external_id = payload.get("ad_id")
            if isinstance(external_id, (int, float)):
                external_id = str(int(external_id))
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
                fgts=False,
                investor=False,
                raw_payload=payload,
            )
        except Exception:
            return NormalizedLeadPayload(
                name="Lead",
                source=self.source,
                development_id=development_id,
                raw_payload=payload,
            )
