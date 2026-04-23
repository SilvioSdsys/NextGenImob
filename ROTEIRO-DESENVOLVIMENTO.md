# Roteiro — Terminais para desenvolvimento e testes (NextGen Imob)

Use este roteiro para abrir, em ordem, todos os terminais necessários para **desktop (backend + workers)**, **web** e **mobile**.  
Caminho base do projeto: `C:\Projetos\nextgenimob`.

---

## Pré-requisitos (uma vez)

- **PostgreSQL** rodando em `localhost:5432` (banco `nextgenimob` criado)
- **Redis** rodando em `localhost:6379`
- **Python 3.12+** e **Node.js 20+** instalados
- (Recomendado) **Criar/usar venv** no `backend/` e no `gamconversao-mock/`

Se quiser subir só PostgreSQL e Redis com Docker:

```powershell
cd C:\Projetos\nextgenimob
docker compose up -d nextgenimob-db nextgenimob-redis
```

*(Se usar o Docker do projeto, o usuário/senha do Postgres pode ser `nextgenimob`/`changeme` — ajuste o `backend\.env` se necessário.)*

---

## ⚠️ Endereço do banco (dois .env)

Existem **dois** arquivos `.env` no projeto:

| Arquivo | Uso | DATABASE_URL típico |
|--------|-----|----------------------|
| **backend/.env** | Desenvolvimento local (PostgreSQL como serviço) | `...@**localhost**:5432/nextgenimob` |
| **.env** (raiz) | Docker Compose | `...@**nextgenimob-db**:5432/...` (hostname do container) |

O backend foi ajustado para **sempre** carregar **backend/.env** (e não o .env da raiz). Assim, mesmo que você inicie o uvicorn a partir da raiz do projeto, o backend usa `localhost` e não tenta conectar em `nextgenimob-db` (que só existe dentro do Docker). Se antes dava timeout após reiniciar, era provável que o .env da raiz estivesse sendo lido e o backend ficava tentando conectar no host errado.

Para desenvolvimento local, confira se **backend/.env** tem `DATABASE_URL=...@localhost:5432/...` (ou `127.0.0.1` se preferir).

---

## ⚠️ Após reiniciar os terminais

- Ordem útil: **Mock (8001)** → **Backend (8000)** → **Web**.
- Se der timeout: DevTools → Network (requisição em *Pending*?); confira se a **porta 8000** não está em uso por outro processo.

---

## Ordem recomendada dos terminais

| # | Uso              | Porta(s)     | Obrigatório para web? | Obrigatório para mobile? |
|---|------------------|-------------|------------------------|---------------------------|
| 1 | PostgreSQL + Redis (Docker) | 5432, 6379 | Sim (backend usa) | Sim |
| 2 | GamConversao Mock (login)   | 8001       | Sim (login)       | Sim (login)           |
| 3 | Backend FastAPI             | 8000       | Sim                | Sim                    |
| 4 | Celery Worker               | —          | Opcional (tasks)   | Opcional                |
| 5 | Web (Vite)                  | 5173/5174  | Sim (front web)   | Não                     |
| 6 | Mobile (Expo)               | 8081 etc.  | Não                | Sim (app mobile)       |

---

## Comandos por terminal (PowerShell)

### Terminal 1 — PostgreSQL + Redis (Docker) *(se não estiverem rodando)*

```powershell
cd C:\Projetos\nextgenimob
docker compose up -d nextgenimob-db nextgenimob-redis
```

*(Se PostgreSQL e Redis já estiverem instalados e rodando no Windows, pule este terminal.)*

---

### Terminal 2 — GamConversao Mock (login JWT)

```powershell
cd C:\Projetos\nextgenimob\gamconversao-mock
if (!(Test-Path ".\.venv\Scripts\Activate.ps1")) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

- Deixe rodando.
- Login na web/mobile usa este mock; sem ele o health do backend fica "degraded" e o login pode falhar.

---

### Terminal 3 — Backend NextGen (API)

```powershell
cd C:\Projetos\nextgenimob\backend
if (!(Test-Path ".\.venv\Scripts\Activate.ps1")) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
alembic upgrade head
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API: `http://localhost:8000`
- Health: `http://localhost:8000/health` ou `http://localhost:8000/api/v1/health` (conforme roteamento do projeto)
- **Reinicie este terminal** após alterar `.env` ou CORS.

---

### Terminal 4 — Celery Worker *(opcional)*

```powershell
cd C:\Projetos\nextgenimob\backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
celery -A app.workers.celery_app worker -Q inventory,roulette,notifications,default -c 4
```

- Necessário se for usar filas (ex.: roleta, notificações, **importação Excel do inventário**).

---

### Terminal 5 — Web (Vite)

```powershell
cd C:\Projetos\nextgenimob\web
if (!(Test-Path ".\node_modules")) { npm install }
npm run dev
```

- Abre em `http://localhost:5173` ou `http://localhost:5174` se 5173 estiver ocupada.
- Use esta URL para testar o Kanban e o drag-and-drop (CORS deve permitir a origem que o Vite mostrar).

---

### Terminal 6 — Mobile (Expo)

```powershell
cd C:\Projetos\nextgenimob\mobile
if (!(Test-Path ".\node_modules")) { npm install }
npx expo start
```

- **Emulador:** tecla `a` (Android) ou `i` (iOS no Mac).
- **Celular físico:** app Expo Go + QR code; no `.env` do mobile use o IP do seu PC em vez de `localhost` para `EXPO_PUBLIC_API_URL` e `EXPO_PUBLIC_GAMCONVERSAO_URL`.

---

## Resumo rápido (copiar e colar em 5 terminais)

**Terminal 1 — Mock**
```powershell
cd C:\Projetos\nextgenimob\gamconversao-mock
.\.venv\Scripts\Activate.ps1
python -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

**Terminal 2 — Backend**
```powershell
cd C:\Projetos\nextgenimob\backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 3 — Web**
```powershell
cd C:\Projetos\nextgenimob\web
npm run dev
```

**Terminal 4 — Mobile** *(opcional)*
```powershell
cd C:\Projetos\nextgenimob\mobile
npx expo start
```

**Terminal 5 — Celery** *(opcional)*
```powershell
cd C:\Projetos\nextgenimob\backend
.\.venv\Scripts\Activate.ps1
celery -A app.workers.celery_app worker -Q inventory,roulette,notifications,default -c 4
```

---

## Testes rápidos

- **Health (backend):**  
  `Invoke-WebRequest -Uri http://localhost:8000/health -UseBasicParsing | Select-Object -ExpandProperty Content`
- **Web:** abrir `http://localhost:5173` (ou 5174) → Login → Leads → arrastar card no Kanban.
- **Mobile:** após `npx expo start`, escanear QR code ou abrir emulador.

---

## Observações

1. **CORS:** o backend libera `http://localhost:5173` e `http://localhost:5174`. Se o Vite usar outra porta, inclua em `backend\.env` em `CORS_ORIGINS`.
2. **Reiniciar backend:** sempre que alterar `backend\.env` ou lógica de CORS, pare (Ctrl+C) e suba de novo o uvicorn no Terminal 2.
3. **Seed (primeira vez):**  
   `cd C:\Projetos\nextgenimob\backend` e depois `python ..\scripts\seed_dev.py` (se existir).

4. **Se aparecer `ModuleNotFoundError` (ex.: `openpyxl`)**: quase sempre é porque o terminal não está com o venv ativo ou o `pip install -r requirements.txt` não foi executado naquele ambiente. Ative o venv e rode o `pip install` novamente.
