"""Validação PRE-6C: tabelas AI no PostgreSQL."""
from sqlalchemy import text

from app.core.database import sync_session_factory

SQL = """
SELECT tablename FROM pg_tables
WHERE schemaname = 'public'
AND tablename IN ('sentiment_alerts', 'attendance_audits', 'ai_lead_scores', 'ai_models')
ORDER BY tablename
"""

def main() -> None:
    with sync_session_factory() as db:
        tables = db.execute(text(SQL)).fetchall()
        found = [t[0] for t in tables]
        expected = ["ai_lead_scores", "ai_models", "attendance_audits", "sentiment_alerts"]
        assert found == expected, f"Tabelas faltando: {set(expected) - set(found)}"
        print("OK — todas as tabelas AI presentes:", found)


if __name__ == "__main__":
    main()
