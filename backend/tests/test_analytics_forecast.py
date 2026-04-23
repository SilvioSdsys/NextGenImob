"""Testes do forecast VGV (funções puras — sem Postgres)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.services.analytics_forecast_service import (
    _insufficient_payload,
    _linear_regression_forecast,
    build_forecast_payload,
)


def test_insufficient_data():
    out = build_forecast_payload([])
    assert out["modelo_usado"] == "insufficient_data"
    assert out["data_points"] == 0
    assert out["weekly_forecast"] == []


def test_linear_regression_branch():
    rows = [
        {"week_start": datetime(2024, 1, 1, tzinfo=timezone.utc), "vgv_week": 100_000.0},
        {"week_start": datetime(2024, 1, 8, tzinfo=timezone.utc), "vgv_week": 110_000.0},
        {"week_start": datetime(2024, 1, 15, tzinfo=timezone.utc), "vgv_week": 120_000.0},
        {"week_start": datetime(2024, 1, 22, tzinfo=timezone.utc), "vgv_week": 130_000.0},
    ]
    out = build_forecast_payload(rows)
    assert out["modelo_usado"] == "linear_regression"
    assert out["data_points"] == 4
    assert len(out["weekly_forecast"]) == 13
    assert out["forecast_vgv_90d"] > 0


def test_linear_regression_single_point():
    out = _linear_regression_forecast([{"vgv_week": 50_000.0}], 1)
    assert out["modelo_usado"] == "linear_regression"
    assert out["forecast_vgv_90d"] == pytest.approx(50_000.0 * 13, rel=0.01)


def test_insufficient_payload_shape():
    p = _insufficient_payload(2)
    assert p["confidence"] == "low"
    assert "message" in p
