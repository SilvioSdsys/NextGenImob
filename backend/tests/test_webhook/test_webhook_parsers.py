"""Testes dos parsers de payload (Facebook, VivaReal, Zap, OLX, Generic)."""
import pytest

from app.models.lead import LeadSourceEnum
from app.parsers import get_parser, PARSERS
from app.parsers.facebook import FacebookParser
from app.parsers.vivareal import VivaRealParser
from app.parsers.zapimoveis import ZapImoveisParser
from app.parsers.olx import OLXParser
from app.parsers.generic import GenericParser, FIELD_ALIASES


DEV_ID = 99


# --- Facebook ---
def test_facebook_parser_valid_payload():
    payload = {
        "leadgen_id": "1234567890",
        "field_data": [
            {"name": "full_name", "values": ["João Silva"]},
            {"name": "email", "values": ["joao@email.com"]},
            {"name": "phone_number", "values": ["(11) 99999-4532"]},
            {"name": "possui_fgts", "values": ["Sim"]},
            {"name": "utm_source", "values": ["facebook_ads"]},
        ],
    }
    parser = FacebookParser()
    assert parser.can_parse(payload) is True
    out = parser.parse(payload, DEV_ID)
    assert out.name == "João Silva"
    assert out.email == "joao@email.com"
    assert out.phone == "+5511999994532"
    assert out.source == LeadSourceEnum.facebook
    assert out.external_id == "1234567890"
    assert out.fgts is True
    assert out.utm_source == "facebook_ads"
    assert out.development_id == DEV_ID


def test_facebook_parser_missing_fields():
    """Campos opcionais ausentes → phone None; name e email preenchidos (name min 2 chars)."""
    payload = {
        "field_data": [
            {"name": "full_name", "values": ["João Silva"]},
            {"name": "email", "values": ["a@b.com"]},
        ],
    }
    parser = FacebookParser()
    out = parser.parse(payload, DEV_ID)
    assert out.name == "João Silva"
    assert out.email == "a@b.com"
    assert out.phone is None
    assert out.source == LeadSourceEnum.facebook


def test_facebook_can_parse_only_with_field_data():
    assert FacebookParser().can_parse({"field_data": []}) is True
    assert FacebookParser().can_parse({"lead": {}}) is False


def test_facebook_fgts_values():
    for val in ["Sim", "sim", "S", "1", "true"]:
        payload = {
            "field_data": [
                {"name": "full_name", "values": ["Maria Santos"]},
                {"name": "email", "values": ["test@example.com"]},
                {"name": "possui_fgts", "values": [val]},
            ],
        }
        out = FacebookParser().parse(payload, DEV_ID)
        assert out.fgts is True
        assert out.email == "test@example.com"


# --- VivaReal ---
def test_vivareal_parser_valid():
    payload = {
        "listing": {"id": "VR-12345"},
        "lead": {
            "name": "Maria Oliveira",
            "email": "maria@email.com",
            "phone": "11988887777",
        },
        "tracking": {"utm_source": "vivareal", "utm_medium": "cpc"},
    }
    parser = VivaRealParser()
    assert parser.can_parse(payload) is True
    out = parser.parse(payload, DEV_ID)
    assert out.name == "Maria Oliveira"
    assert out.email == "maria@email.com"
    assert out.phone == "+5511988887777"
    assert out.external_id == "VR-12345"
    assert out.utm_source == "vivareal"


def test_vivareal_can_parse():
    assert VivaRealParser().can_parse({"lead": {}, "listing": {}}) is True
    assert VivaRealParser().can_parse({"field_data": []}) is False


# --- Zap Imóveis ---
def test_zapimoveis_parser_valid():
    payload = {
        "contact": {"name": "Carlos Souza", "email": "carlos@email.com", "ddd": "11", "phone": "987654321"},
        "listing": {"externalId": "ZAP-99887"},
    }
    parser = ZapImoveisParser()
    assert parser.can_parse(payload) is True
    out = parser.parse(payload, DEV_ID)
    assert out.name == "Carlos Souza"
    assert out.email == "carlos@email.com"
    assert out.phone == "+5511987654321"
    assert out.external_id == "ZAP-99887"


def test_zapimoveis_can_parse_requires_ddd():
    assert ZapImoveisParser().can_parse({"contact": {"ddd": "11"}}) is True
    assert ZapImoveisParser().can_parse({"contact": {}}) is False


# --- OLX ---
def test_olx_parser_valid():
    payload = {
        "ad_id": "OLX-55443322",
        "buyer": {"name": "Ana Costa", "email": "ana@email.com", "phone": "21977776666"},
    }
    parser = OLXParser()
    assert parser.can_parse(payload) is True
    out = parser.parse(payload, DEV_ID)
    assert out.name == "Ana Costa"
    assert out.email == "ana@email.com"
    assert out.phone == "+5521977776666"
    assert out.external_id == "OLX-55443322"


def test_olx_can_parse():
    assert OLXParser().can_parse({"buyer": {}}) is True
    assert OLXParser().can_parse({"ad_id": "x"}) is True
    assert OLXParser().can_parse({"field_data": []}) is False


# --- Generic ---
def test_generic_parser_aliases():
    payload = {"nome": "Cliente", "telefone": "11999998888", "e-mail": "c@d.com"}
    parser = GenericParser()
    out = parser.parse(payload, DEV_ID)
    assert out.name == "Cliente"
    assert out.phone == "+5511999998888"
    assert out.email == "c@d.com"
    assert out.source == LeadSourceEnum.manual


def test_generic_always_can_parse():
    assert GenericParser().can_parse({}) is True
    assert GenericParser().can_parse({"anything": 1}) is True


def test_generic_nested():
    payload = {"contact": {"name": "Nested", "email": "n@e.com"}}
    out = GenericParser().parse(payload, DEV_ID)
    assert out.name == "Nested"
    assert out.email == "n@e.com"


# --- Registry ---
def test_get_parser_returns_facebook_for_field_data():
    p = get_parser({"field_data": []})
    assert isinstance(p, FacebookParser)


def test_get_parser_returns_vivareal_for_lead_listing():
    p = get_parser({"lead": {}, "listing": {}})
    assert isinstance(p, VivaRealParser)


def test_get_parser_returns_generic_last():
    p = get_parser({"random": "data"})
    assert isinstance(p, GenericParser)


def test_phone_normalization_e164():
    parser = GenericParser()
    assert parser.normalize_phone("(11) 99999-4532") == "+5511999994532"
    assert parser.normalize_phone("11999994532") == "+5511999994532"
    assert parser.normalize_phone("+5511999994532") == "+5511999994532"
    assert parser.normalize_phone("invalid") is None
    assert parser.normalize_phone(None) is None
