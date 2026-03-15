"""Parser para payload Zap Imóveis (DDD + phone separados)."""
from app.models.lead import LeadSourceEnum
from app.schemas.webhook import NormalizedLeadPayload
from app.parsers.base import BaseParser


class ZapImoveisParser(BaseParser):
    source = LeadSourceEnum.zapimoveis

    def can_parse(self, payload: dict) -> bool:
        contact = payload.get("contact") or {}
        return "contact" in payload and "ddd" in contact

    def parse(self, payload: dict, development_id: int) -> NormalizedLeadPayload:
        try:
            contact = payload.get("contact") or {}
            listing = payload.get("listing") or {}
            ddd = (contact.get("ddd") or "").strip()
            phone_raw = (contact.get("phone") or "").strip()
            if ddd and phone_raw:
                full_phone = f"+55{ddd}{phone_raw}"
            else:
                full_phone = phone_raw or ddd
            phone = self.normalize_phone(full_phone) if full_phone else None
            name = (contact.get("name") or "").strip() or "Lead"
            email = self.normalize_email(contact.get("email"))
            external_id = listing.get("externalId")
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
