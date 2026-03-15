# nextgenimob

Monorepo do sistema imobiliário NextGen Imob.

## Estrutura

- **backend/** — API FastAPI 0.115 + SQLAlchemy 2.0 + Alembic + Celery 5
- **web/** — Frontend React 18 + TypeScript + Vite + Zustand + shadcn/ui + Tailwind 3.4
- **mobile/** — App React Native Expo SDK 51 + TypeScript + Expo Router
- **scripts/** — Scripts Python utilitários
- **docs/** — Documentação

## Pré-requisitos

- Python 3.12+, Node.js 20+
- PostgreSQL 16 em `:5432` (banco `nextgenimob` criado)
- Redis 7 em `:6379`

## Setup do ambiente de desenvolvimento

### Primeira vez (ordem importa)

**Terminal 1 — GamConversao Mock**
```bash
cd gamconversao-mock
pip install -r requirements.txt
uvicorn main:app --port 8001 --reload
# Gera private_key.pem e public_key.pem automaticamente na primeira execução
```

**Configurar `backend/.env`**
```bash
cd backend
cp .env.example .env
# 1. Gerar ENCRYPTION_KEY:
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# 2. Copiar GAMCONVERSAO_PUBLIC_KEY de http://localhost:8001/api/v1/public-key
#    Substituir quebras de linha por \n dentro das aspas duplas no .env
```

**Terminal 2 — Backend NextGen**
```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Terminal 3 — Celery Workers**
```bash
cd backend
celery -A app.workers.celery_app worker -Q roulette,notifications,default -c 4
```

**Seed do banco (apenas uma vez)**
```bash
cd backend
python ../scripts/seed_dev.py
```

**Health check**
```bash
python scripts/check_env.py
# Deve terminar com: ✅ Tudo OK!
```

**Terminal 4 — Frontend Web**
```bash
cd web
cp .env.local.example .env.local
npm install && npm run dev
# http://localhost:5173
```

**Terminal 5 — App Mobile (opcional)**
```bash
cd mobile
cp .env.example .env
npm install && npx expo start
# i = iOS Simulator | a = Android Emulator
# Dispositivo físico: trocar localhost pelo IP da máquina no .env
```

### Credenciais de teste

| Email                    | Senha       | Role    |
|--------------------------|-------------|---------|
| admin@nextgen.dev        | admin123    | Admin   |
| gerente@nextgen.dev      | gerente123  | Manager |
| corretor1@nextgen.dev    | corretor123 | Broker  |
| corretor2@nextgen.dev    | corretor123 | Broker  |
| corretor3@nextgen.dev    | corretor123 | Broker  |
| corretor4@nextgen.dev    | corretor123 | Broker  |

### Testar webhook manualmente

```bash
# 1. Buscar o webhook_secret do tenant (inserido pelo seed ou via SQL):
#    SELECT webhook_secret FROM tenants WHERE id = 1;
#    Ou usar qualquer string e preencher manualmente na tabela.

# 2. Gerar assinatura HMAC:
python -c "
import hmac, hashlib, json
body = json.dumps({'name':'Lead Teste','phone':'11999994532','email':'teste@email.com'}).encode()
secret = b'SEU_WEBHOOK_SECRET'
print('X-Hub-Signature-256: sha256=' + hmac.new(secret, body, hashlib.sha256).hexdigest())
"

# 3. Enviar (substituir 1 pelo id do development criado pelo seed):
# curl -X POST http://localhost:8000/api/v1/leads/webhook/1 \
#   -H 'Content-Type: application/json' \
#   -H 'X-Hub-Signature-256: sha256=VALOR_ACIMA' \
#   -d '{"name":"Lead Teste","phone":"11999994532","email":"teste@email.com"}'
# Deve retornar 201 e o lead aparecer no Kanban em < 5s
```

## Health check

```bash
curl http://localhost:8000/health
```

Retorno esperado: HTTP 200 com `status`: `healthy` ou `degraded` e detalhes em `services`.

Para verificação completa do ambiente (PostgreSQL, Redis, mock, backend, JWT, seed):

```bash
python scripts/check_env.py
```

## Licença

Proprietário.
