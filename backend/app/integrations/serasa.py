"""
Cliente Serasa Experian API. Modo mock quando SERASA_API_KEY vazio.
"""
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _score_to_risk(score: int) -> str:
    if score >= 700:
        return "low"
    if score >= 500:
        return "medium"
    if score >= 300:
        return "high"
    return "very_high"


class SerasaClient:
    def __init__(self) -> None:
        self.api_key = settings.SERASA_API_KEY
        self.is_mock = not bool(self.api_key)

    def query_cpf(self, cpf_digits: str) -> dict:
        """
        Consulta score para CPF (11 dígitos).
        Retorno: {score, risk_label, raw_response} (CPF removido do raw_response).
        """
        if self.is_mock:
            return self._mock_query(cpf_digits)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                "https://api.serasaexperian.com.br/v1/queries/credit-score",
                json={"document": cpf_digits},
                headers=headers,
            )
            resp.raise_for_status()
        data = resp.json()
        score = data.get("score", {}).get("score", 0)
        safe_response = {
            k: v
            for k, v in data.items()
            if k not in ("document", "cpf", "documentNumber")
        }
        return {
            "score": score,
            "risk_label": _score_to_risk(score),
            "raw_response": safe_response,
        }

    def _mock_query(self, cpf_digits: str) -> dict:
        last_digit = int(cpf_digits[-1]) if cpf_digits else 0
        if last_digit <= 2:
            score = 820
        elif last_digit <= 5:
            score = 580
        elif last_digit <= 8:
            score = 350
        else:
            score = 180
        logger.info(
            "[MOCK Serasa] CPF ***%s → score=%s",
            cpf_digits[-4:] if len(cpf_digits) >= 4 else "****",
            score,
        )
        return {
            "score": score,
            "risk_label": _score_to_risk(score),
            "raw_response": {"mock": True, "score": score},
        }
