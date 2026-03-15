#!/usr/bin/env python3
"""
Seed de desenvolvimento — NextGen Imob.
Cria dados mínimos para o frontend e mobile funcionarem:
  - 1 tenant (se não existir)
  - 3 developments (empreendimentos)
  - 1 roulette_config por development (brokers = corretor1..4)
  - 10 leads de exemplo cobrindo todos os 8 stages do Kanban

NOTAS DE COMPATIBILIDADE (baseadas no retorno do Prompt 1-F):
  - Users (id 1–6) vivem no GamConversao Mock, NÃO neste banco.
  - Este script usa psycopg (v3) para conexão síncrona (evita bugs de encoding do psycopg2 no Windows).
  - Idempotente: rodar duas vezes não duplica dados.

Uso:
  cd backend
  python ../scripts/seed_dev.py
"""
import json
import os
import sys

_script_dir = os.path.dirname(os.path.abspath(__file__))
_repo_root = os.path.dirname(_script_dir)
_backend_dir = os.path.join(_repo_root, "backend")
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

os.chdir(_backend_dir)

# Carregar .env do backend
_env_path = os.path.join(_backend_dir, ".env")
_DEFAULT_SYNC_URL = "postgresql://postgres:postgres@localhost:5432/nextgenimob"
_raw_url = _DEFAULT_SYNC_URL
if os.path.exists(_env_path):
    with open(_env_path, encoding="utf-8", errors="replace") as _f:
        for _line in _f:
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _k, _, _v = _line.partition("=")
            _k = _k.strip().strip("\ufeff")
            _v = _v.strip()
            if (_v.startswith('"') and _v.endswith('"')) or (_v.startswith("'") and _v.endswith("'")):
                _v = _v[1:-1].replace("\\n", "\n")
            os.environ[_k] = _v
            if _k == "DATABASE_URL":
                _raw_url = _v

SYNC_URL = (
    _raw_url.replace("postgresql+asyncpg://", "postgresql://")
    .replace("postgresql+psycopg2://", "postgresql://")
)

from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import create_engine

# Usar psycopg (v3): evita UnicodeDecodeError do psycopg2 no Windows. Instalar: pip install "psycopg[binary]"
try:
    import psycopg  # noqa: F401
except ModuleNotFoundError:
    print("Erro: o driver 'psycopg' (v3) nao esta instalado.")
    print("  No terminal, ative o venv do backend e rode: pip install \"psycopg[binary]\"")
    print("  Ex.: cd backend && .venv\\Scripts\\activate && pip install \"psycopg[binary]\"")
    sys.exit(1)

engine = create_engine(
    SYNC_URL.replace("postgresql://", "postgresql+psycopg://", 1),
    echo=False,
)
SyncSession = sessionmaker(bind=engine)

TENANT_ID = 1
ADMIN_ID = 1
BROKER_IDS = [3, 4, 5, 6]


def has_data(db: Session, table: str) -> bool:
    return db.execute(
        text(f"SELECT COUNT(*) FROM {table} WHERE tenant_id = :t"),
        {"t": TENANT_ID},
    ).scalar() > 0


def seed_tenant(db: Session) -> None:
    """Garante que o tenant 1 existe (FK de developments e leads)."""
    r = db.execute(text("SELECT id FROM tenants WHERE id = :t"), {"t": TENANT_ID}).fetchone()
    if r:
        print("  tenant ja existe (id=1)")
        return
    db.execute(
        text("""
            INSERT INTO tenants (id, name, slug, plan, is_active)
            VALUES (:id, :name, :slug, 'professional', true)
        """),
        {"id": TENANT_ID, "name": "NextGen Dev", "slug": "nextgen-dev"},
    )
    db.execute(text("SELECT setval(pg_get_serial_sequence('tenants', 'id'), (SELECT COALESCE(max(id), 1) FROM tenants))"))
    print("  tenant criado (id=1, slug=nextgen-dev)")


def seed_developments(db: Session) -> list:
    if has_data(db, "developments"):
        ids = [
            r[0]
            for r in db.execute(
                text("SELECT id FROM developments WHERE tenant_id = :t ORDER BY id LIMIT 3"),
                {"t": TENANT_ID},
            ).fetchall()
        ]
        print(f"  developments ja existem (ids={ids})")
        return ids

    data = [
        dict(
            name="Residencial Aurora",
            address="Av. Paulista, 1000, São Paulo, SP, 01310-100",
            city="São Paulo",
            state="SP",
            status="launched",
            total_units=120,
            min_entry=20.00,
            max_disc=5.00,
        ),
        dict(
            name="Torres Verdes",
            address="Rua das Flores, 500, Campinas, SP, 13010-050",
            city="Campinas",
            state="SP",
            status="pre_launch",
            total_units=80,
            min_entry=25.00,
            max_disc=3.00,
        ),
        dict(
            name="Parque Horizonte",
            address="Rod. Anhanguera, km 45, Jundiaí, SP, 13201-000",
            city="Jundiaí",
            state="SP",
            status="construction",
            total_units=200,
            min_entry=15.00,
            max_disc=7.00,
        ),
    ]
    ids = []
    for d in data:
        row = db.execute(
            text("""
                INSERT INTO developments
                  (tenant_id, created_by, name, address, city, state, status,
                   total_units, min_entry_percent, max_discount_percent)
                VALUES
                  (:tenant_id, :created_by, :name, :address, :city, :state, :status,
                   :total_units, :min_entry, :max_disc)
                RETURNING id
            """),
            {
                "tenant_id": TENANT_ID,
                "created_by": ADMIN_ID,
                **d,
            },
        ).fetchone()
        ids.append(row[0])
        print(f"  development '{d['name']}' (id={row[0]})")
    return ids


def seed_roulette_configs(db: Session, dev_ids: list) -> None:
    if has_data(db, "roulette_configs"):
        print("  roulette_configs ja existem")
        return

    brokers_json = json.dumps(
        [
            {"user_id": uid, "active": True, "order": i, "specialties": []}
            for i, uid in enumerate(BROKER_IDS)
        ]
    )
    for dev_id in dev_ids:
        db.execute(
            text("""
                INSERT INTO roulette_configs
                  (tenant_id, development_id, brokers, timeout_seconds,
                   distribution_mode, is_active,
                   working_hours_start, working_hours_end, weekend_active, created_by)
                VALUES
                  (:t, :d, CAST(:b AS jsonb), 120, 'round_robin', true,
                   '08:00', '20:00', false, :c)
            """),
            {"t": TENANT_ID, "d": dev_id, "b": brokers_json, "c": ADMIN_ID},
        )
        print(f"  roulette_config para development_id={dev_id}")


def seed_leads(db: Session, dev_ids: list) -> None:
    if has_data(db, "leads"):
        print("  leads ja existem")
        return

    from cryptography.fernet import Fernet
    from app.core.config import get_settings

    key = get_settings().ENCRYPTION_KEY
    try:
        fernet = Fernet(key.encode() if isinstance(key, str) else key)
    except (ValueError, Exception) as e:
        print("  ERRO: ENCRYPTION_KEY no backend/.env esta invalida (ex.: COLE_AQUI).")
        print("  Gere uma chave valida e cole no .env:")
        print("    python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\"")
        print("  Depois no .env: ENCRYPTION_KEY=<valor_gerado>")
        raise SystemExit(1) from e
    enc = lambda v: fernet.encrypt(v.encode())

    # stages: usar valores do enum no banco (negotiating, não negotiation)
    leads = [
        dict(
            name="Pedro Alves",
            ph="+5511911110001",
            em="pedro@email.com",
            src="facebook",
            stg="new",
            sc=85,
            sl="hot",
            tags=["fgts", "urgente"],
            oid=None,
            di=0,
        ),
        dict(
            name="Lucia Ferreira",
            ph="+5511911110002",
            em="lucia@email.com",
            src="instagram",
            stg="new",
            sc=40,
            sl="cold",
            tags=[],
            oid=None,
            di=1,
        ),
        dict(
            name="Isabela Moura",
            ph="+5511911110010",
            em="isabela@email.com",
            src="facebook",
            stg="new",
            sc=92,
            sl="hot",
            tags=["urgente", "fgts"],
            oid=None,
            di=2,
        ),
        dict(
            name="Marcos Costa",
            ph="+5511911110003",
            em="marcos@email.com",
            src="vivareal",
            stg="contacted",
            sc=72,
            sl="warm",
            tags=["financiamento"],
            oid=BROKER_IDS[0],
            di=0,
        ),
        dict(
            name="Fernanda Lima",
            ph="+5511911110004",
            em="fernanda@email.com",
            src="zapimoveis",
            stg="qualified",
            sc=90,
            sl="hot",
            tags=["fgts", "investidor"],
            oid=BROKER_IDS[1],
            di=0,
        ),
        dict(
            name="Ricardo Souza",
            ph="+5511911110005",
            em="ricardo@email.com",
            src="site",
            stg="visit_scheduled",
            sc=68,
            sl="warm",
            tags=["primeiro_imovel"],
            oid=BROKER_IDS[2],
            di=2,
        ),
        dict(
            name="Camila Rocha",
            ph="+5511911110006",
            em="camila@email.com",
            src="manual",
            stg="proposal",
            sc=55,
            sl="warm",
            tags=[],
            oid=BROKER_IDS[0],
            di=1,
        ),
        dict(
            name="Bruno Nunes",
            ph="+5511911110007",
            em="bruno@email.com",
            src="indicacao",
            stg="negotiating",
            sc=95,
            sl="hot",
            tags=["high_ticket"],
            oid=BROKER_IDS[3],
            di=2,
        ),
        dict(
            name="Vanessa Dias",
            ph="+5511911110008",
            em="vanessa@email.com",
            src="whatsapp",
            stg="won",
            sc=88,
            sl="hot",
            tags=["fgts"],
            oid=BROKER_IDS[1],
            di=0,
        ),
        dict(
            name="Eduardo Pinto",
            ph="+5511911110009",
            em="eduardo@email.com",
            src="olx",
            stg="lost",
            sc=20,
            sl="cold",
            tags=[],
            oid=BROKER_IDS[2],
            di=1,
        ),
    ]

    for l in leads:
        dev_id = dev_ids[l["di"]] if l["di"] < len(dev_ids) else dev_ids[0]
        db.execute(
            text("""
                INSERT INTO leads
                  (tenant_id, name, phone_encrypted, email_encrypted,
                   source, stage, development_interest_id, owner_id,
                   score, score_label, tags, fgts, investor,
                   enrichment_status, created_by)
                VALUES
                  (:t, :name, :ph, :em,
                   :src, :stg, :dev_id, :oid,
                   :sc, :sl, :tags, :fgts, :inv,
                   'completed', :c)
            """),
            {
                "t": TENANT_ID,
                "name": l["name"],
                "ph": enc(l["ph"]),
                "em": enc(l["em"]),
                "src": l["src"],
                "stg": l["stg"],
                "dev_id": dev_id,
                "oid": l["oid"],
                "sc": l["sc"],
                "sl": l["sl"],
                "tags": l["tags"],
                "fgts": "fgts" in l["tags"],
                "inv": "investidor" in l["tags"],
                "c": ADMIN_ID,
            },
        )
        print(f"  lead '{l['name']}' (stage={l['stg']})")


def main():
    print("\nNextGen Imob — Seed de Desenvolvimento\n")
    with SyncSession() as db:
        try:
            print("Tenant...")
            seed_tenant(db)

            print("\nDevelopments...")
            dev_ids = seed_developments(db)

            print("\nRoulette configs...")
            seed_roulette_configs(db, dev_ids)

            print("\nLeads de exemplo...")
            seed_leads(db, dev_ids)

            db.commit()
            print("""
Seed concluido!

Credenciais (GamConversao Mock em :8001):
   admin@nextgen.dev     / admin123    → admin
   gerente@nextgen.dev   / gerente123  → manager
   corretor1@nextgen.dev / corretor123 → broker (user_id=3)
   corretor2@nextgen.dev / corretor123 → broker (user_id=4)
   corretor3@nextgen.dev / corretor123 → broker (user_id=5)
   corretor4@nextgen.dev / corretor123 → broker (user_id=6)

URLs:
   Backend API:  http://localhost:8000/api/v1
   API Docs:     http://localhost:8000/docs
   Frontend Web: http://localhost:5173
   GamConversao: http://localhost:8001
""")
        except Exception as e:
            db.rollback()
            print(f"\nErro: {e}")
            raise


if __name__ == "__main__":
    main()
