# Scripts

Scripts Python utilitários (seed, import, etc.).

**Importante:** no estado atual do projeto, os scripts "oficiais" de desenvolvimento ficam em `backend/scripts/`
e devem ser executados a partir de `backend/` (ex.: `python scripts/check_env.py`, `python scripts/seed_dev.py`).

## Checagem de padrões (CI / pré-push)

Na raiz do repositório:

```bash
python scripts/project_health_check.py
```

Falha se houver `**variavel.__dict__` em `backend/app` (antipadrão SQLAlchemy + Pydantic que costuma gerar 500).

## Política obrigatória de testes (mudanças futuras)

Na raiz do repositório:

```bash
python scripts/enforce_test_policy.py
```

Regras aplicadas:

- Mudou `backend/app/**/*.py` -> precisa mudar `backend/tests/test_*.py`
- Mudou `web/src/**/*.{ts,tsx}` -> precisa mudar `web/src/**/*.test.{ts,tsx}`

No CI (PR), o pipeline falha se a política não for atendida.

No frontend (`web/`):

```bash
npm run check:repo   # mesmo script Python (precisa de `python` no PATH)
npm run test         # Vitest (ex.: utilitários de visita)
npm run build
```

Teste de smoke da API de visitas (exige PostgreSQL, como os demais testes async):

Windows (cmd):

```bat
cd backend
set PYTHONPATH=.
set TEST_DATABASE_URL=postgresql+asyncpg://USER:PASS@localhost:5432/DBNAME
pytest tests/test_visits_flow.py -v
```

Linux/macOS:

```bash
cd backend
export PYTHONPATH=.
export TEST_DATABASE_URL=postgresql+asyncpg://USER:PASS@localhost:5432/DBNAME
pytest tests/test_visits_flow.py -v
```

Suite backend completa com PostgreSQL:

```bash
cd backend
export PYTHONPATH=.
export TEST_DATABASE_URL=postgresql+asyncpg://USER:PASS@localhost:5432/DBNAME
pytest -v --tb=short
```

## Gate único de qualidade (1 comando)

Na raiz:

```bash
python scripts/qa_gate.py
```

Ou no `web/`:

```bash
npm run qa:repo
```

Modo rápido (smoke de backend para visitas):

```bash
python scripts/qa_gate.py --fast
# ou
cd web && npm run qa:fast
```

Observações:
- Usa `TEST_DATABASE_URL` do ambiente.
- Se ausente, tenta carregar de `.env.test` (raiz) ou `backend/.env.test`.
- Se ainda ausente, reaproveita `DATABASE_URL` de `backend/.env` (convertendo para `postgresql+asyncpg://` quando necessário).
- Se ainda ausente, assume `postgresql+asyncpg://postgres:postgres@localhost:5432/nextgen_test`.
- Exige PostgreSQL acessível para a etapa de backend.

Arquivo de exemplo:

```bash
cp .env.test.example .env.test
```

## Commit seguro reutilizável (Windows/PowerShell)

Na raiz:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\git-commit-safe.ps1 -Message "sua mensagem"
```

O script:
- faz `git add -A`;
- remove do stage artefatos locais comuns (`node_modules`, `dist`, `__pycache__`, `*.pyc`, `.pytest_cache`, `celerybeat-schedule*`, logs);
- mostra o `git status --short`;
- cria o commit apenas se houver arquivos staged.
