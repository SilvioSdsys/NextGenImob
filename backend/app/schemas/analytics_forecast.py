"""Schemas — forecast VGV (analytics)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class WeeklyForecastPointResponse(BaseModel):
    ds: str
    yhat: float
    yhat_lower: float
    yhat_upper: float


class ForecastResponse(BaseModel):
    forecast_vgv_90d: float
    confidence: Literal["low", "medium", "high"]
    data_points: int
    weekly_forecast: list[WeeklyForecastPointResponse] = Field(default_factory=list)
    modelo_usado: Literal["prophet", "linear_regression", "insufficient_data"]
    message: Optional[str] = None
