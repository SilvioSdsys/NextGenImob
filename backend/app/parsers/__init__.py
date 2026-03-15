"""Registry de parsers: ordem = específicos primeiro, genérico por último."""
from app.parsers.base import BaseParser
from app.parsers.facebook import FacebookParser
from app.parsers.vivareal import VivaRealParser
from app.parsers.zapimoveis import ZapImoveisParser
from app.parsers.olx import OLXParser
from app.parsers.generic import GenericParser

PARSERS: list[BaseParser] = [
    FacebookParser(),
    VivaRealParser(),
    ZapImoveisParser(),
    OLXParser(),
    GenericParser(),
]


def get_parser(payload: dict) -> BaseParser:
    """Retorna o primeiro parser que reconhece o payload."""
    for parser in PARSERS:
        if parser.can_parse(payload):
            return parser
    return GenericParser()
