"""Parser para payload VivaReal."""
from app.models.lead import LeadSourceEnum
from app.schemas.webhook import NormalizedLeadPayload
from app.parsers.base import BaseParser


class VivaRealParser(BaseParser):
    source = LeadSourceEnum.vivareal

    def can_parse(self, payload: dict) -> bool:
        return "lead" in payload and "listing" in payload

    def parse(self, payload: dict, development_id: int) -> NormalizedLeadPayload:
        try:
            lead = payload.get("lead") or {}
            listing = payload.get("listing") or {}
            tracking = payload.get("tracking") or {}
            name = (lead.get("name") or "").strip() or "Lead"
            email = self.normalize_email(lead.get("email"))
            phone = self.normalize_phone(lead.get("phone"))
            external_id = listing.get("id")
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
                utm_source=tracking.get("utm_source"),
                utm_medium=tracking.get("utm_medium"),
                utm_campaign=tracking.get("utm_campaign"),
                raw_payload=payload,
            )
        except Exception:
            return NormalizedLeadPayload(
                name="Lead",
                source=self.source,
                development_id=development_id,
                raw_payload=payload,
            )
