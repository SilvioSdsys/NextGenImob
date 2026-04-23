"""Testes — auditoria de atendimento (Prompt 6-B)."""

from __future__ import annotations

from unittest.mock import patch

from app.services.attendance_audit_service import audit_attendance


def test_audit_attendance_mock_mode():
    with patch("app.services.attendance_audit_service.MOCK_MODE", True):
        result = audit_attendance(
            "Olá, meu nome é Carlos, sou corretor da empresa e estou aqui para ajudar na sua busca."
        )
        assert "overall_score" in result
        assert 0.0 <= result["overall_score"] <= 10.0
        assert "feedback" in result
        assert isinstance(result["improvement_tips"], list)


def test_audit_short_text_returns_mock():
    with patch("app.services.attendance_audit_service.MOCK_MODE", False):
        result = audit_attendance("Curto")
        assert result.get("mock") is True
