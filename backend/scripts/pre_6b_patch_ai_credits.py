#!/usr/bin/env python3
"""
PRE-6B — Corrige included_ai_credits do Enterprise e wallet AI do tenant 1 (dev).

Uso (a partir da pasta backend, com .env apontando para Postgres):
  cd backend
  python scripts/pre_6b_patch_ai_credits.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_backend = Path(__file__).resolve().parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

from sqlalchemy import select, update

from app.core.database import sync_session_factory
from app.models.billing import CreditWallet, SubscriptionPlan


def main() -> None:
    with sync_session_factory() as db:
        db.execute(
            update(SubscriptionPlan)
            .where(SubscriptionPlan.name == "Enterprise")
            .values(included_ai_credits=1000)
        )

        db.execute(
            update(CreditWallet).where(CreditWallet.tenant_id == 1).values(ai_credits=200)
        )

        db.commit()

        plan = db.execute(select(SubscriptionPlan).where(SubscriptionPlan.name == "Enterprise")).scalar_one_or_none()
        wallet = db.execute(select(CreditWallet).where(CreditWallet.tenant_id == 1)).scalar_one_or_none()
        if not plan:
            raise SystemExit("Plano Enterprise não encontrado. Aplique a migration 0021 antes.")
        if not wallet:
            raise SystemExit("CreditWallet do tenant 1 não encontrada. Aplique a migration 0021 antes.")

        print(f"Enterprise included_ai_credits: {plan.included_ai_credits}")
        print(f"Tenant 1 ai_credits: {wallet.ai_credits}")


if __name__ == "__main__":
    main()
