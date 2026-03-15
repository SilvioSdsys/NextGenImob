"""
Cria o banco de dados nextgenimob no PostgreSQL local se não existir.
Uso: python scripts/create_db.py
"""
import sys

try:
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
except ImportError:
    print("Instale psycopg2: pip install psycopg2-binary")
    sys.exit(1)

# Conexão no banco padrão 'postgres' (não no nextgenimob)
CONNECTION_URI = "postgresql://postgres:Silvio2026@localhost:5432/postgres"
DB_NAME = "nextgenimob"


def main():
    conn = None
    try:
        conn = psycopg2.connect(CONNECTION_URI)
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = conn.cursor()

        cur.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (DB_NAME,),
        )
        if cur.fetchone():
            print(f"O banco '{DB_NAME}' já existe.")
        else:
            cur.execute(f'CREATE DATABASE "{DB_NAME}"')
            print(f"Banco '{DB_NAME}' criado com sucesso.")

        cur.close()
    except psycopg2.OperationalError as e:
        print(f"Erro de conexão: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    main()
