"""Verifica tabelas LGPD no PostgreSQL (PRE-FIX_TestSuite)."""
from sqlalchemy import text

from app.core.database import sync_session_factory


def main() -> None:
    with sync_session_factory() as db:
        tabelas = db.execute(
            text(
                """
                SELECT tablename FROM pg_tables
                WHERE schemaname = 'public'
                AND tablename IN ('consent_logs', 'lgpd_requests')
                ORDER BY tablename
                """
            )
        ).fetchall()
        found = [t[0] for t in tabelas]
        assert "consent_logs" in found, "FALTANDO: consent_logs"
        assert "lgpd_requests" in found, "FALTANDO: lgpd_requests"
        print("OK — tabelas LGPD presentes:", found)


if __name__ == "__main__":
    main()
