"""PRE-7B: verificar tabelas ERP no Postgres."""
from sqlalchemy import text

from app.core.database import sync_session_factory

SQL = """
SELECT tablename FROM pg_tables
WHERE schemaname = 'public'
AND tablename IN ('tenant_erp_configs', 'erp_sync_logs')
ORDER BY tablename
"""


def main() -> None:
    with sync_session_factory() as db:
        rows = db.execute(text(SQL)).fetchall()
        found = [t[0] for t in rows]
        assert "tenant_erp_configs" in found, "FALTANDO: tenant_erp_configs"
        assert "erp_sync_logs" in found, "FALTANDO: erp_sync_logs"
        print("OK — tabelas ERP presentes:", found)


if __name__ == "__main__":
    main()
