"""
Análise de sentimento via GPT-4o mini (OpenAI).

Modo mock (sem OPENAI_API_KEY): retorno neutro com confidence 0.5.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
MOCK_MODE = not OPENAI_API_KEY

DETECTED_SIGNALS = [
    "muito_positivo",
    "interesse_compra",
    "urgencia_compra",
    "objecao_preco",
    "objecao_localizacao",
    "objecao_tamanho",
    "frustrado",
    "impaciente",
    "comparando_concorrente",
    "pedido_desconto",
    "duvida_qualidade",
    "ameaca_desistencia",
]

SENTIMENT_SYSTEM_PROMPT = (
    "Você é um analisador de sentimento especializado em conversas imobiliárias brasileiras.\n"
    "Analise a mensagem e retorne APENAS um JSON válido com a estrutura:\n"
    "{\n"
    '  "sentiment": "very_positive|positive|neutral|negative|very_negative",\n'
    '  "confidence": 0.0-1.0,\n'
    '  "summary": "Uma frase descrevendo o tom detectado",\n'
    '  "detected_signals": ["lista de sinais da lista fornecida que se aplicam"]\n'
    "}\n\n"
    "Sinais possíveis: "
    + ", ".join(DETECTED_SIGNALS)
    + "\n\n"
    "Contexto: mensagem de um potencial comprador de imóvel.\n"
    "Negative = hesitação, objeção de preço, comparação com concorrente.\n"
    "Very_negative = ameaça de desistência, reclamação, insatisfação clara.\n"
    "Very_positive = entusiasmo, intenção clara de compra, urgência positiva.\n"
)


def analyze_sentiment(text: str, context: str = "") -> dict[str, Any]:
    if MOCK_MODE or len(text.strip()) < 10:
        return {
            "sentiment": "neutral",
            "confidence": 0.5,
            "summary": "Análise em modo mock — configure OPENAI_API_KEY para análise real.",
            "detected_signals": [],
            "mock": True,
        }

    try:
        from openai import OpenAI

        client = OpenAI(api_key=OPENAI_API_KEY)
        user_message = f"Contexto: {context}\n\nMensagem: {text}"

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SENTIMENT_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            max_tokens=300,
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        raw = response.choices[0].message.content or "{}"
        result = json.loads(raw)
        result["raw"] = raw
        return result
    except Exception as e:
        logger.exception("Erro na análise de sentimento: %s", e)
        return {
            "sentiment": "neutral",
            "confidence": 0.0,
            "summary": f"Erro na análise: {str(e)[:100]}",
            "detected_signals": [],
            "error": True,
        }


def should_alert_manager(sentiment: str, confidence: float, signals: list) -> bool:
    sigs = list(signals or [])
    if sentiment == "very_negative" and confidence > 0.6:
        return True
    if sentiment == "negative" and confidence > 0.75:
        return True
    if "ameaca_desistencia" in sigs:
        return True
    if "pedido_desconto" in sigs and sentiment in ("negative", "very_negative"):
        return True
    return False
