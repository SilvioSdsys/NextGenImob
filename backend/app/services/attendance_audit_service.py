"""
Auditoria de atendimento (GPT-4o mini). Modo mock sem OPENAI_API_KEY.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
MOCK_MODE = not OPENAI_API_KEY

AUDIT_SYSTEM_PROMPT = """
Você é um supervisor de vendas imobiliárias avaliando a qualidade de um atendimento.
Avalie o texto fornecido (transcrição de áudio ou notas) e retorne APENAS um JSON:
{
  "overall_score": 0.0-10.0,
  "score_greeting": 0.0-10.0,
  "score_qualification": 0.0-10.0,
  "score_pitch": 0.0-10.0,
  "score_objection": 0.0-10.0,
  "score_next_step": 0.0-10.0,
  "feedback": "Feedback construtivo em 2-3 frases",
  "improvement_tips": ["dica 1", "dica 2", "dica 3"]
}

Critérios:
- greeting (Apresentação): Se apresentou pelo nome, foi cordial, profissional
- qualification (Qualificação): Perguntou sobre necessidades, prazo, budget, FGTS
- pitch (Pitch): Mencionou diferenciais do empreendimento (localização, acabamento, etc.)
- objection (Objeções): Tratou objeções de forma construtiva sem pressionar
- next_step (Próximo passo): Definiu claramente a próxima ação (visita, envio de proposta, etc.)

Score 10 = excelente. Score < 5 = precisa de melhoria urgente.
"""


def audit_attendance(transcription: str, lead_context: str = "") -> dict[str, Any]:
    if MOCK_MODE or len(transcription.strip()) < 20:
        return {
            "overall_score": 7.5,
            "score_greeting": 8.0,
            "score_qualification": 7.0,
            "score_pitch": 8.5,
            "score_objection": 6.5,
            "score_next_step": 7.5,
            "feedback": "Atendimento em modo mock — configure OPENAI_API_KEY para auditoria real.",
            "improvement_tips": ["Configure OPENAI_API_KEY para análise real"],
            "mock": True,
        }

    try:
        from openai import OpenAI

        client = OpenAI(api_key=OPENAI_API_KEY)
        user_msg = f"Contexto do lead: {lead_context}\n\nTranscrição do atendimento:\n{transcription}"

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": AUDIT_SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            max_tokens=500,
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        raw = response.choices[0].message.content or "{}"
        result = json.loads(raw)
        result["raw"] = raw
        return result
    except Exception as e:
        logger.exception("Erro na auditoria de atendimento: %s", e)
        return {
            "overall_score": 0.0,
            "score_greeting": 0.0,
            "score_qualification": 0.0,
            "score_pitch": 0.0,
            "score_objection": 0.0,
            "score_next_step": 0.0,
            "feedback": f"Erro na análise: {str(e)[:100]}",
            "improvement_tips": [],
            "error": True,
        }
