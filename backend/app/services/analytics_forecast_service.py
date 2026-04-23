"""
Forecasting de VGV (leads won) — Prophet com fallback para regressão linear.

Prophet é opcional: ImportError ou erro em fit/predict → regressão linear.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import numpy as np
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

_WEEKLY_VGV_SQL = """
WITH won_sales AS (
    SELECT DISTINCT ON (l.id)
        l.id AS lead_id,
        DATE_TRUNC('week', l.updated_at AT TIME ZONE 'UTC') AS week_start,
        u.current_price::double precision AS vgv
    FROM leads l
    INNER JOIN proposals p ON p.lead_id = l.id AND p.status = 'won'
    INNER JOIN units u ON u.id = p.unit_id
    WHERE l.tenant_id = :tenant_id
      AND l.stage = 'won'
      AND l.deleted_at IS NULL
      AND l.updated_at >= :since
      {dev_filter}
    ORDER BY l.id, p.updated_at DESC NULLS LAST, p.id DESC
)
SELECT week_start, COUNT(*)::int AS sales_count, COALESCE(SUM(vgv), 0)::double precision AS vgv_week
FROM won_sales
GROUP BY week_start
ORDER BY week_start
"""


def _fetch_weekly_rows_sync(db: Session, tenant_id: int, since: datetime, development_id: Optional[int]) -> list[dict[str, Any]]:
    dev_filter = "AND l.development_interest_id = :development_id" if development_id is not None else ""
    q = _WEEKLY_VGV_SQL.format(dev_filter=dev_filter)
    params: dict[str, Any] = {"tenant_id": tenant_id, "since": since}
    if development_id is not None:
        params["development_id"] = development_id
    result = db.execute(text(q), params)
    return [dict(r._mapping) for r in result]


async def _fetch_weekly_rows_async(
    db: AsyncSession, tenant_id: int, since: datetime, development_id: Optional[int]
) -> list[dict[str, Any]]:
    dev_filter = "AND l.development_interest_id = :development_id" if development_id is not None else ""
    q = _WEEKLY_VGV_SQL.format(dev_filter=dev_filter)
    params: dict[str, Any] = {"tenant_id": tenant_id, "since": since}
    if development_id is not None:
        params["development_id"] = development_id
    result = await db.execute(text(q), params)
    return [dict(r._mapping) for r in result]


def _insufficient_payload(data_points: int) -> dict[str, Any]:
    return {
        "forecast_vgv_90d": 0.0,
        "confidence": "low",
        "data_points": data_points,
        "weekly_forecast": [],
        "modelo_usado": "insufficient_data",
        "message": "Dados insuficientes para forecasting confiável. Mínimo: 4 semanas de histórico.",
    }


def _prophet_forecast(rows: list[dict[str, Any]], data_points: int) -> dict[str, Any]:
    try:
        import pandas as pd
        from prophet import Prophet

        df = pd.DataFrame(
            [
                {"ds": row["week_start"], "y": float(row["vgv_week"] or 0)}
                for row in rows
            ]
        )
        df["ds"] = pd.to_datetime(df["ds"], utc=True).dt.tz_convert(None)

        model = Prophet(
            yearly_seasonality=False,
            weekly_seasonality=True,
            daily_seasonality=False,
            changepoint_prior_scale=0.1,
            interval_width=0.80,
        )
        model.fit(df)

        future = model.make_future_dataframe(periods=13, freq="W")
        forecast = model.predict(future)

        hist_max = df["ds"].max()
        future_only = forecast[forecast["ds"] > hist_max].head(13)
        if future_only.empty:
            future_only = forecast.tail(13)

        weekly: list[dict[str, Any]] = []
        for _, row in future_only.iterrows():
            ds = row["ds"]
            ds_str = str(ds.date()) if hasattr(ds, "date") else str(ds)[:10]
            weekly.append(
                {
                    "ds": ds_str,
                    "yhat": max(0.0, float(row["yhat"])),
                    "yhat_lower": max(0.0, float(row["yhat_lower"])),
                    "yhat_upper": max(0.0, float(row["yhat_upper"])),
                }
            )

        forecast_vgv_90d = sum(w["yhat"] for w in weekly)
        if data_points >= 52:
            confidence = "high"
        elif data_points >= 30:
            confidence = "medium"
        else:
            confidence = "low"

        return {
            "forecast_vgv_90d": round(float(forecast_vgv_90d), 2),
            "confidence": confidence,
            "data_points": data_points,
            "weekly_forecast": weekly,
            "modelo_usado": "prophet",
        }
    except ImportError:
        logger.info("Prophet não disponível — fallback regressão linear")
        return _linear_regression_forecast(rows, data_points)
    except Exception as e:
        logger.error("Erro no Prophet: %s", e)
        return _linear_regression_forecast(rows, data_points)


def _linear_regression_forecast(rows: list[dict[str, Any]], data_points: int) -> dict[str, Any]:
    y = np.array([float(r["vgv_week"] or 0) for r in rows], dtype=float)
    x = np.arange(len(y), dtype=float)

    if len(x) < 2:
        avg = float(y.mean()) if len(y) > 0 else 0.0
        return {
            "forecast_vgv_90d": round(avg * 13, 2),
            "confidence": "low",
            "data_points": data_points,
            "weekly_forecast": [],
            "modelo_usado": "linear_regression",
        }

    coeffs = np.polyfit(x, y, 1)
    slope, intercept = coeffs[0], coeffs[1]

    future_x = np.arange(len(y), len(y) + 13, dtype=float)
    future_y = np.maximum(slope * future_x + intercept, 0.0)

    last_week = rows[-1]["week_start"]
    if isinstance(last_week, datetime):
        anchor = last_week
        if anchor.tzinfo is not None:
            anchor = anchor.replace(tzinfo=None)
    else:
        anchor = datetime.now(timezone.utc).replace(tzinfo=None)

    weekly: list[dict[str, Any]] = []
    for i, v in enumerate(future_y):
        wk = anchor + timedelta(days=7 * (i + 1))
        weekly.append(
            {
                "ds": wk.date().isoformat(),
                "yhat": round(float(v), 2),
                "yhat_lower": round(float(v) * 0.7, 2),
                "yhat_upper": round(float(v) * 1.3, 2),
            }
        )

    conf = "medium" if data_points >= 20 else "low"
    return {
        "forecast_vgv_90d": round(float(future_y.sum()), 2),
        "confidence": conf,
        "data_points": data_points,
        "weekly_forecast": weekly,
        "modelo_usado": "linear_regression",
    }


def build_forecast_payload(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Monta o dict de resposta a partir das séries semanais já carregadas."""
    data_points = len(rows)
    if data_points < 4:
        return _insufficient_payload(data_points)
    if data_points >= 30:
        return _prophet_forecast(rows, data_points)
    return _linear_regression_forecast(rows, data_points)


async def get_forecast(
    tenant_id: int,
    period: str = "30d",
    development_id: Optional[int] = None,
    db: Optional[AsyncSession] = None,
    redis=None,
) -> dict[str, Any]:
    """
    Forecasting de VGV para ~90 dias (13 semanas).
    Cache Redis 300s quando `redis` informado.
    """
    cache_key = f"analytics:{tenant_id}:forecast:{period}:{development_id if development_id is not None else 'all'}"

    if redis is not None:
        try:
            cached = await redis.get(cache_key)
            if cached:
                return json.loads(cached)
        except Exception as e:
            logger.debug("forecast cache get falhou: %s", e)

    days_map = {"7d": 7, "30d": 30, "90d": 90}
    lookback_days = max(days_map.get(period, 30) * 3, 90)
    since = datetime.now(timezone.utc) - timedelta(days=lookback_days)

    if db is None:
        raise ValueError("db (AsyncSession) é obrigatório")

    rows = await _fetch_weekly_rows_async(db, tenant_id, since, development_id)
    result_data = build_forecast_payload(rows)

    if redis is not None:
        try:
            await redis.setex(cache_key, 300, json.dumps(result_data, default=str))
        except Exception as e:
            logger.debug("forecast cache set falhou: %s", e)

    return result_data


def get_forecast_sync(
    tenant_id: int,
    period: str = "30d",
    development_id: Optional[int] = None,
    db: Optional[Session] = None,
    redis_sync=None,
) -> dict[str, Any]:
    """Versão síncrona para Celery (pré-aquecimento de cache)."""
    cache_key = f"analytics:{tenant_id}:forecast:{period}:{development_id if development_id is not None else 'all'}"

    if redis_sync is not None:
        try:
            cached = redis_sync.get(cache_key)
            if cached:
                return json.loads(cached)
        except Exception as e:
            logger.debug("forecast cache get (sync) falhou: %s", e)

    days_map = {"7d": 7, "30d": 30, "90d": 90}
    lookback_days = max(days_map.get(period, 30) * 3, 90)
    since = datetime.now(timezone.utc) - timedelta(days=lookback_days)

    if db is None:
        raise ValueError("db (Session) é obrigatório")

    rows = _fetch_weekly_rows_sync(db, tenant_id, since, development_id)
    result_data = build_forecast_payload(rows)

    if redis_sync is not None:
        try:
            redis_sync.setex(cache_key, 300, json.dumps(result_data, default=str))
        except Exception as e:
            logger.debug("forecast cache set (sync) falhou: %s", e)

    return result_data
