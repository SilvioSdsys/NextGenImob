"""Analytics — forecast VGV (feature analytics_ai)."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import CurrentUser, get_db, require_permission
from app.core.redis_client import get_redis
from app.middleware.feature_access import require_feature
from app.schemas.analytics_forecast import ForecastResponse, WeeklyForecastPointResponse
from app.services.analytics_forecast_service import get_forecast

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/forecast", response_model=ForecastResponse)
async def forecast_vgv(
    period: str = Query("30d", description="Período base (7d, 30d, 90d)"),
    development_id: Optional[int] = Query(None, description="Filtrar por empreendimento de interesse do lead"),
    user: CurrentUser = Depends(require_permission("analytics:read")),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(require_feature("analytics_ai")),
):
    """
    Forecast de VGV (valor de vendas ganhas) para ~90 dias, com Prophet ou regressão linear.
    """
    try:
        redis = await get_redis()
    except Exception:
        redis = None
    raw = await get_forecast(
        tenant_id=user.tenant_id,
        period=period,
        development_id=development_id,
        db=db,
        redis=redis,
    )
    weekly = [
        WeeklyForecastPointResponse(
            ds=w["ds"],
            yhat=float(w["yhat"]),
            yhat_lower=float(w["yhat_lower"]),
            yhat_upper=float(w["yhat_upper"]),
        )
        for w in raw.get("weekly_forecast") or []
    ]
    return ForecastResponse(
        forecast_vgv_90d=float(raw["forecast_vgv_90d"]),
        confidence=raw["confidence"],
        data_points=int(raw["data_points"]),
        weekly_forecast=weekly,
        modelo_usado=raw["modelo_usado"],
        message=raw.get("message"),
    )
