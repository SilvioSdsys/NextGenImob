"""Lista índices por tabela (Passo 2.3 FIX_TestSuite). Uso: python scripts/list_table_indexes.py"""
from sqlalchemy import text

from app.core.database import sync_session_factory

TABELAS = [
    "leads",
    "units",
    "roulette_assignments",
    "lead_interactions",
    "gamification_events",
    "audit_logs_imob",
]


def main() -> None:
    with sync_session_factory() as db:
        for tabela in TABELAS:
            indices = db.execute(
                text(
                    """
                    SELECT indexname
                    FROM pg_indexes
                    WHERE schemaname = 'public'
                      AND tablename = :t
                      AND indexname NOT LIKE '%_pkey'
                    ORDER BY indexname
                    """
                ),
                {"t": tabela},
            ).fetchall()
            print(f"\n{tabela}:")
            if not indices:
                print("  (nenhum ou tabela inexistente)")
            for idx in indices:
                print(f"  {idx[0]}")


if __name__ == "__main__":
    main()
