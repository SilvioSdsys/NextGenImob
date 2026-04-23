#!/usr/bin/env python3
"""
Seed de desenvolvimento — NextGen Imob.
Cria dados mínimos para o frontend e mobile funcionarem:
  - 1 tenant (se não existir)
  - 3 developments multi-tipologia (Aurora vertical 2 torres, Vale Verde lotes, Parque casas)
  - 1 roulette_config por development (brokers = corretor1..4)
  - 10 leads de exemplo cobrindo todos os 8 stages do Kanban

NOTAS DE COMPATIBILIDADE (baseadas no retorno do Prompt 1-F):
  - Users (id 1–6) vivem no GamConversao Mock, NÃO neste banco.
  - Este script usa psycopg (v3) para conexão síncrona (evita bugs de encoding do psycopg2 no Windows).
  - Idempotente: rodar duas vezes não duplica dados.

Uso:
  cd backend
  alembic upgrade head   # obrigatorio para colunas layout_type / block / section / category
  python scripts/seed_dev.py

  PRE-6B: o seed atualiza Enterprise (included_ai_credits=1000) e credit_wallets.ai_credits=200
  para tenant 1. Para só corrigir billing sem rerodar demo: python scripts/pre_6b_patch_ai_credits.py

  Base ja populada (developments antigos): o seed nao recria empreendimentos.
  Para demo multi-tipologia do zero: DB vazio ou apagar developments/units do tenant 1.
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


def seed_enterprise_ai_billing(db: Session) -> None:
    """
    PRE-6B / Prompt 6-A: plano Enterprise com included_ai_credits=1000 (novos ambientes + dev).
    Wallet do tenant 1 recebe 200 créditos AI para testar inferência ML localmente.
    """
    db.execute(
        text("""
            UPDATE subscription_plans
            SET included_ai_credits = 1000
            WHERE name = 'Enterprise'
        """)
    )
    row = db.execute(
        text("SELECT included_ai_credits FROM subscription_plans WHERE name = 'Enterprise'")
    ).fetchone()
    if row:
        print(f"  Enterprise included_ai_credits={row[0]}")
    else:
        print("  aviso: plano Enterprise não encontrado (rode migrations 0021+)")

    db.execute(
        text("UPDATE credit_wallets SET ai_credits = 200 WHERE tenant_id = :t"),
        {"t": TENANT_ID},
    )
    w = db.execute(
        text("SELECT ai_credits FROM credit_wallets WHERE tenant_id = :t"),
        {"t": TENANT_ID},
    ).fetchone()
    if w:
        print(f"  credit_wallets tenant {TENANT_ID} ai_credits={w[0]}")
    else:
        print(f"  aviso: sem credit_wallets para tenant {TENANT_ID} (0021 cria na migração)")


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
    # Sempre garantir que os 3 empreendimentos de demo existam e tenham layout_type correto.
    # Se o banco já tiver dados antigos, atualizamos layout_type e depois a seed de units faz a regeneração necessária.
    data = [
        dict(
            name="Residencial Aurora",
            description="2 torres — demo espelho vertical multi-bloco",
            address="Av. Paulista, 1000, São Paulo, SP, 01310-100",
            city="São Paulo",
            state="SP",
            status="launched",
            total_units=30,
            min_entry=20.00,
            max_disc=5.00,
            layout_type="vertical",
        ),
        dict(
            name="Loteamento Vale Verde",
            description="Lotes por quadra — demo horizontal",
            address="Estrada Municipal 450, Atibaia, SP, 12946-000",
            city="Atibaia",
            state="SP",
            status="launched",
            total_units=40,
            min_entry=25.00,
            max_disc=3.00,
            layout_type="horizontal",
        ),
        dict(
            name="Parque Horizonte",
            description="Casas em condomínio fechado — demo horizontal",
            address="Rod. Anhanguera, km 45, Jundiaí, SP, 13201-000",
            city="Jundiaí",
            state="SP",
            status="construction",
            total_units=24,
            min_entry=15.00,
            max_disc=7.00,
            layout_type="horizontal",
        ),
    ]
    ids: list[int] = []
    for d in data:
        existing = db.execute(
            text(
                "SELECT id FROM developments WHERE tenant_id = :t AND name = :name"
            ),
            {"t": TENANT_ID, "name": d["name"]},
        ).fetchone()
        if existing:
            dev_id = existing[0]
            # Atualiza apenas layout_type (e alguns campos básicos se quiser manter demo coerente).
            db.execute(
                text(
                    """
                    UPDATE developments
                    SET layout_type = :layout_type
                    WHERE id = :id AND tenant_id = :t
                    """
                ),
                {"layout_type": d["layout_type"], "id": dev_id, "t": TENANT_ID},
            )
            ids.append(dev_id)
            print(f"  development '{d['name']}' já existe (id={dev_id}) — layout_type={d['layout_type']}")
        else:
            row = db.execute(
                text(
                    """
                    INSERT INTO developments
                      (tenant_id, created_by, name, description, address, city, state, status,
                       total_units, min_entry_percent, max_discount_percent, layout_type)
                    VALUES
                      (:tenant_id, :created_by, :name, :description, :address, :city, :state, :status,
                       :total_units, :min_entry, :max_disc, :layout_type)
                    RETURNING id
                    """
                ),
                {
                    "tenant_id": TENANT_ID,
                    "created_by": ADMIN_ID,
                    **d,
                },
            ).fetchone()
            dev_id = row[0]
            ids.append(dev_id)
            print(f"  development '{d['name']}' criado (id={dev_id})")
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


def _statuses_shuffled(n: int, n_avail: int, n_res: int, n_sold: int, n_blk: int):
    import random

    random.seed(42)
    L = (
        ["available"] * n_avail
        + ["reserved"] * n_res
        + ["sold"] * n_sold
        + ["blocked"] * n_blk
    )
    assert len(L) == n, (len(L), n)
    random.shuffle(L)
    return L


def seed_units(db: Session, dev_ids: list) -> list:
    """Multi-tipologia: Aurora (2 torres), Vale Verde (lotes), Parque (casas). Idempotente."""
    # Se existem units antigas sem os campos novos (block/section/category),
    # precisamos regenerar por desenvolvimento de demo para o frontend mudar de layout.
    ids: list[int] = []

    from datetime import datetime, timezone, timedelta

    def res_fields(status: str):
        if status != "reserved":
            return None, None
        return datetime.now(timezone.utc) + timedelta(days=7), BROKER_IDS[0]

    assert len(dev_ids) >= 3, "precisa de 3 developments"

    # --- 1) Residencial Aurora: 2 torres × 3 andares × 5 unidades = 30 ---
    dev_aurora = dev_ids[0]
    aurora_units_count = (
        db.execute(
            text(
                "SELECT COUNT(*) FROM units WHERE tenant_id=:t AND development_id=:d"
            ),
            {"t": TENANT_ID, "d": dev_aurora},
        ).scalar()
        or 0
    )
    aurora_missing = db.execute(
        text(
            "SELECT COUNT(*) FROM units WHERE tenant_id=:t AND development_id=:d AND block IS NULL"
        ),
        {"t": TENANT_ID, "d": dev_aurora},
    ).scalar() or 0
    regen_aurora = (aurora_missing > 0) or (aurora_units_count == 0)
    if regen_aurora:
        db.execute(
            text("DELETE FROM units WHERE tenant_id=:t AND development_id=:d"),
            {"t": TENANT_ID, "d": dev_aurora},
        )
        print(f"  regenerando units de Aurora (block faltando: {aurora_missing})")

    if regen_aurora:
        st_aurora = _statuses_shuffled(30, 20, 5, 3, 2)
        k = 0
        for bloco in ("A", "B"):
            for andar in range(1, 4):
                for letra in ("1", "2", "3", "4", "5"):
                    status = st_aurora[k]
                    k += 1
                    ru, rb = res_fields(status)
                    is_23 = letra in ("1", "2", "3")
                    u_type = "2br" if is_23 else "3br"
                    area = 75.0 if is_23 else 95.0
                    base = 680000.0 if is_23 else 850000.0
                    un = f"{bloco}{andar}{letra}"
                    row = db.execute(
                        text("""
                            INSERT INTO units
                              (tenant_id, development_id, floor, unit_number, block, section, category,
                               type, area_m2, base_price, current_price, status, reserved_until, reserved_by)
                            VALUES
                              (:t, :dev_id, :floor, :un, :block, NULL, 'apartment',
                               :typ, :area, :base, :cur, :status, :res_until, :res_by)
                            RETURNING id
                        """),
                        {
                            "t": TENANT_ID,
                            "dev_id": dev_aurora,
                            "floor": andar,
                            "un": un,
                            "block": f"Torre {bloco}",
                            "typ": u_type,
                            "area": area,
                            "base": base,
                            "cur": base,
                            "status": status,
                            "res_until": ru,
                            "res_by": rb,
                        },
                    ).fetchone()
                    ids.append(row[0])
        print(f"  Aurora: 30 unidades (Torre A/B)")
    else:
        aurora_ids = [
            r[0]
            for r in db.execute(
                text(
                    "SELECT id FROM units WHERE tenant_id=:t AND development_id=:d ORDER BY id"
                ),
                {"t": TENANT_ID, "d": dev_aurora},
            ).fetchall()
        ]
        ids.extend(aurora_ids)
        print(f"  Aurora: usando units existentes ({len(aurora_ids)} unidades)")

    # --- 2) Loteamento Vale Verde: 4 quadras × 10 lotes = 40 ---
    dev_vv = dev_ids[1]
    vv_units_count = (
        db.execute(
            text(
                "SELECT COUNT(*) FROM units WHERE tenant_id=:t AND development_id=:d"
            ),
            {"t": TENANT_ID, "d": dev_vv},
        ).scalar()
        or 0
    )
    vv_missing = db.execute(
        text(
            "SELECT COUNT(*) FROM units WHERE tenant_id=:t AND development_id=:d AND (section IS NULL OR category <> 'lot')"
        ),
        {"t": TENANT_ID, "d": dev_vv},
    ).scalar() or 0
    regen_vv = (vv_missing > 0) or (vv_units_count == 0)
    if regen_vv:
        db.execute(
            text("DELETE FROM units WHERE tenant_id=:t AND development_id=:d"),
            {"t": TENANT_ID, "d": dev_vv},
        )
        print(f"  regenerando units de Vale Verde (incompatíveis: {vv_missing})")

    if regen_vv:
        st_vv = _statuses_shuffled(40, 25, 8, 5, 2)
        k = 0
        for quadra in range(1, 5):
            for lote in range(1, 11):
                status = st_vv[k]
                k += 1
                ru, rb = res_fields(status)
                area = 250.0 + (lote * 10)
                base = 180000.0 + (quadra * 20000)
                un = f"Q{quadra}-L{lote:02d}"
                row = db.execute(
                    text("""
                        INSERT INTO units
                          (tenant_id, development_id, floor, unit_number, block, section, category,
                           type, area_m2, base_price, current_price, status, reserved_until, reserved_by)
                        VALUES
                          (:t, :dev_id, 0, :un, NULL, :section, 'lot',
                           'commercial', :area, :base, :cur, :status, :res_until, :res_by)
                        RETURNING id
                    """),
                    {
                        "t": TENANT_ID,
                        "dev_id": dev_vv,
                        "un": un,
                        "section": f"Quadra {quadra}",
                        "area": area,
                        "base": base,
                        "cur": base,
                        "status": status,
                        "res_until": ru,
                        "res_by": rb,
                    },
                ).fetchone()
                ids.append(row[0])
        print(f"  Vale Verde: 40 lotes")
    else:
        vv_ids = [
            r[0]
            for r in db.execute(
                text(
                    "SELECT id FROM units WHERE tenant_id=:t AND development_id=:d ORDER BY id"
                ),
                {"t": TENANT_ID, "d": dev_vv},
            ).fetchall()
        ]
        ids.extend(vv_ids)
        print(f"  Vale Verde: usando units existentes ({len(vv_ids)} unidades)")

    # --- 3) Parque Horizonte: 3 quadras × 8 casas = 24 ---
    dev_ph = dev_ids[2]
    ph_units_count = (
        db.execute(
            text(
                "SELECT COUNT(*) FROM units WHERE tenant_id=:t AND development_id=:d"
            ),
            {"t": TENANT_ID, "d": dev_ph},
        ).scalar()
        or 0
    )
    ph_missing = db.execute(
        text(
            "SELECT COUNT(*) FROM units WHERE tenant_id=:t AND development_id=:d AND (section IS NULL OR category <> 'house')"
        ),
        {"t": TENANT_ID, "d": dev_ph},
    ).scalar() or 0
    regen_ph = (ph_missing > 0) or (ph_units_count == 0)
    if regen_ph:
        db.execute(
            text("DELETE FROM units WHERE tenant_id=:t AND development_id=:d"),
            {"t": TENANT_ID, "d": dev_ph},
        )
        print(f"  regenerando units de Parque Horizonte (incompatíveis: {ph_missing})")

    if regen_ph:
        st_ph = _statuses_shuffled(24, 15, 4, 3, 2)
        k = 0
        for quadra in range(1, 4):
            for casa in range(1, 9):
                status = st_ph[k]
                k += 1
                ru, rb = res_fields(status)
                area = 120.0 + (casa * 5)
                base = 550000.0 + (quadra * 30000)
                un = f"Q{quadra}-C{casa:02d}"
                row = db.execute(
                    text("""
                        INSERT INTO units
                          (tenant_id, development_id, floor, unit_number, block, section, category,
                           type, area_m2, base_price, current_price, status, reserved_until, reserved_by)
                        VALUES
                          (:t, :dev_id, 0, :un, NULL, :section, 'house',
                           '3br', :area, :base, :cur, :status, :res_until, :res_by)
                        RETURNING id
                    """),
                    {
                        "t": TENANT_ID,
                        "dev_id": dev_ph,
                        "un": un,
                        "section": f"Quadra {quadra}",
                        "area": area,
                        "base": base,
                        "cur": base,
                        "status": status,
                        "res_until": ru,
                        "res_by": rb,
                    },
                ).fetchone()
                ids.append(row[0])
        print(f"  Parque Horizonte: 24 casas")
    else:
        ph_ids = [
            r[0]
            for r in db.execute(
                text(
                    "SELECT id FROM units WHERE tenant_id=:t AND development_id=:d ORDER BY id"
                ),
                {"t": TENANT_ID, "d": dev_ph},
            ).fetchall()
        ]
        ids.extend(ph_ids)
        print(f"  Parque Horizonte: usando units existentes ({len(ph_ids)} unidades)")

    return ids


def seed_proposals(db: Session, unit_ids: list, lead_ids: list) -> None:
    """Insere 2 propostas (approved, pending_approval). Idempotente."""
    if has_data(db, "proposals"):
        print("  proposals ja existem")
        return

    if len(unit_ids) < 2 or len(lead_ids) < 2:
        print("  skip proposals (precisa de ao menos 2 units e 2 leads)")
        return

    from decimal import Decimal
    # Proposta 1: aprovada
    db.execute(
        text("""
            INSERT INTO proposals
              (tenant_id, lead_id, unit_id, broker_id, entry_value, entry_percent,
               monthly_installments, monthly_value, balloon_schedule, keys_value,
               total_value, discount_value, discount_percent, status, created_by)
            VALUES
              (:t, :lead_id, :unit_id, :broker_id, :entry_value, :entry_percent,
               :monthly_installments, :monthly_value, '[]', :keys_value,
               :total_value, :discount_value, :discount_percent, 'approved', :c)
        """),
        {
            "t": TENANT_ID,
            "lead_id": lead_ids[0],
            "unit_id": unit_ids[0],
            "broker_id": BROKER_IDS[0],
            "entry_value": Decimal("50000.00"),
            "entry_percent": Decimal("20.00"),
            "monthly_installments": 240,
            "monthly_value": Decimal("3500.00"),
            "keys_value": Decimal("12000.00"),
            "total_value": Decimal("450000.00"),
            "discount_value": Decimal("5000.00"),
            "discount_percent": Decimal("1.10"),
            "c": ADMIN_ID,
        },
    )
    # Proposta 2: pendente aprovação
    db.execute(
        text("""
            INSERT INTO proposals
              (tenant_id, lead_id, unit_id, broker_id, entry_value, entry_percent,
               monthly_installments, monthly_value, balloon_schedule, keys_value,
               total_value, discount_value, discount_percent, status, created_by)
            VALUES
              (:t, :lead_id, :unit_id, :broker_id, :entry_value, :entry_percent,
               :monthly_installments, :monthly_value, '[]', :keys_value,
               :total_value, :discount_value, :discount_percent, 'pending_approval', :c)
        """),
        {
            "t": TENANT_ID,
            "lead_id": lead_ids[1],
            "unit_id": unit_ids[1],
            "broker_id": BROKER_IDS[1],
            "entry_value": Decimal("60000.00"),
            "entry_percent": Decimal("22.00"),
            "monthly_installments": 180,
            "monthly_value": Decimal("4200.00"),
            "keys_value": Decimal("15000.00"),
            "total_value": Decimal("520000.00"),
            "discount_value": Decimal("8000.00"),
            "discount_percent": Decimal("1.54"),
            "c": ADMIN_ID,
        },
    )
    print("  proposals criadas (1 approved, 1 pending_approval)")


def main():
    print("\nNextGen Imob — Seed de Desenvolvimento\n")
    with SyncSession() as db:
        try:
            print("Tenant...")
            seed_tenant(db)

            print("\nBilling AI (Enterprise + wallet dev, PRE-6B)...")
            seed_enterprise_ai_billing(db)

            print("\nDevelopments...")
            dev_ids = seed_developments(db)

            print("\nRoulette configs...")
            seed_roulette_configs(db, dev_ids)

            print("\nLeads de exemplo...")
            seed_leads(db, dev_ids)

            lead_ids = [
                r[0]
                for r in db.execute(
                    text("SELECT id FROM leads WHERE tenant_id = :t ORDER BY id LIMIT 5"),
                    {"t": TENANT_ID},
                ).fetchall()
            ]

            print("\nUnits...")
            unit_ids = seed_units(db, dev_ids)

            print("\nProposals...")
            seed_proposals(db, unit_ids, lead_ids)

            db.commit()
            print("""
Seed concluido!

Credenciais (GamConversao Mock em :8001):
   admin@nextgen.dev     / admin123    -> admin
   gerente@nextgen.dev   / gerente123  -> manager
   corretor1@nextgen.dev / corretor123 -> broker (user_id=3)
   corretor2@nextgen.dev / corretor123 -> broker (user_id=4)
   corretor3@nextgen.dev / corretor123 -> broker (user_id=5)
   corretor4@nextgen.dev / corretor123 -> broker (user_id=6)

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
