"""Integração com Expo Push Notifications API."""
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"


def _chunk(messages: list[dict], size: int):
    for i in range(0, len(messages), size):
        yield messages[i : i + size]


class PushService:
    def send_expo_push(self, messages: list[dict]) -> list[dict]:
        """
        Envia push via Expo. Máximo 100 por request; divide em batches.
        Header: Authorization Bearer EXPO_ACCESS_TOKEN.
        Retorna lista de receipts (um por mensagem).
        """
        if not messages:
            return []
        token = settings.EXPO_ACCESS_TOKEN
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        results = []
        with httpx.Client(timeout=10.0) as client:
            for batch in _chunk(messages, 100):
                try:
                    resp = client.post(EXPO_PUSH_URL, json=batch, headers=headers)
                    resp.raise_for_status()
                    data = resp.json()
                    results.extend(data.get("data", []))
                except Exception as e:
                    logger.warning("expo_push_batch_error", extra={"error": str(e)})
                    for _ in batch:
                        results.append({"status": "error", "details": {"error": str(e)}})
        return results

    def invalidate_dead_tokens(
        self,
        receipts: list[dict],
        token_objects: list[Any],
        db: Any,
    ) -> None:
        """Para cada receipt com DeviceNotRegistered/InvalidCredentials, setar is_active=False."""
        from sqlalchemy import update
        from app.models.notification import UserPushToken

        for i, rec in enumerate(receipts):
            if i >= len(token_objects):
                break
            if rec.get("status") != "error":
                continue
            details = rec.get("details") or {}
            err = details.get("error") or ""
            if err not in ("DeviceNotRegistered", "InvalidCredentials"):
                continue
            tok = token_objects[i]
            if hasattr(tok, "id"):
                db.execute(update(UserPushToken).where(UserPushToken.id == tok.id).values(is_active=False))
        try:
            db.commit()
        except Exception:
            db.rollback()
