# Abre os terminais necessários para desenvolvimento NextGen Imob (Web + Backend + Mock + Celery + opcional Mobile)
# Uso:
#   cd C:\Projetos\nextgenimob
#   .\scripts\abrir-terminais-dev.ps1
# Ou, se der problema de ExecutionPolicy:
#   powershell -ExecutionPolicy Bypass -File .\scripts\abrir-terminais-dev.ps1

$base = $PSScriptRoot + "\.."
$base = (Resolve-Path $base).Path

Write-Host "Base: $base" -ForegroundColor Cyan
Write-Host "Abrindo terminais..." -ForegroundColor Green

# Terminal 1 — GamConversao Mock (8001)
Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
cd '$base\gamconversao-mock'
Write-Host '=== GamConversao Mock (porta 8001) ===' -ForegroundColor Yellow
if (!(Test-Path '.\.venv\Scripts\Activate.ps1')) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
Write-Host '=== Build frontend GAM (dist) ===' -ForegroundColor Yellow
cd '$base\gamconversao-mock\frontend'
if (!(Test-Path '.\node_modules')) { npm install }
npm run build
if ($LASTEXITCODE -ne 0) {
  Write-Host 'Build do frontend falhou; iniciando mock com dist existente.' -ForegroundColor Red
}
cd '$base\gamconversao-mock'
python -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload
"@

Start-Sleep -Seconds 1

# Terminal 2 — Backend FastAPI (8000)
Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
cd '$base\backend'
Write-Host '=== Backend NextGen (porta 8000) ===' -ForegroundColor Yellow
if (!(Test-Path '.\.venv\Scripts\Activate.ps1')) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
alembic upgrade head
python -m uvicorn app.main:app --reload --reload-dir app --host 0.0.0.0 --port 8000
"@

Start-Sleep -Seconds 2

# Terminal 3 — Web Vite (5173)
Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
cd '$base\web'
Write-Host '=== Web (Vite) ===' -ForegroundColor Yellow
if (!(Test-Path '.\node_modules')) { npm install }
npm run dev
"@

Start-Sleep -Seconds 1

# Terminal 4 — Celery Worker (OBRIGATÓRIO — todas as filas das Fases 1–6)
# Filas:
#   roulette       — distribuição de leads (Módulo 1)
#   notifications  — push mobile e WhatsApp (Módulo 1)
#   default        — OCR, Serasa, Clicksign, contratos (Módulos 3–4)
#   analytics      — scoring IA, sentimento, forecasting (Fase 5)
#   billing        — grace period, escalação de planos (Módulo 0)
#   financing      — FGTS, documentos bancários, lembretes (Fase 6)
#   lgpd           — anonimização, relatórios de consentimento (Fase 6)
Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
cd '$base\backend'
Write-Host '=== Celery Worker (todas as filas) ===' -ForegroundColor Yellow
if (!(Test-Path '.\.venv\Scripts\Activate.ps1')) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
celery -A app.workers.celery_app worker -Q roulette,notifications,default,analytics,billing,financing,lgpd --pool=solo --loglevel=info
"@

Start-Sleep -Seconds 1

# Terminal 5 — Celery Beat (OBRIGATÓRIO — tasks agendadas)
# Responsável por: billing check, financing poll banco, doc reminders, analytics refresh, LGPD cleanup
Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
cd '$base\backend'
Write-Host '=== Celery Beat (scheduler) ===' -ForegroundColor Yellow
if (!(Test-Path '.\.venv\Scripts\Activate.ps1')) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
celery -A app.workers.celery_app beat --loglevel=info
"@

Start-Sleep -Seconds 2

# Terminal 6 — Seed + Health Check (roda uma vez e fecha)
Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
cd '$base\backend'
Write-Host '=== Seed + Health Check ===' -ForegroundColor Yellow
if (!(Test-Path '.\.venv\Scripts\Activate.ps1')) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH='.'
if (-not $env:TEST_DATABASE_URL) {
  $envTestFileRoot = Join-Path '$base' '.env.test'
  $envTestFileBackend = Join-Path '$base\backend' '.env.test'
  $envTestFile = $null
  if (Test-Path $envTestFileRoot) { $envTestFile = $envTestFileRoot }
  elseif (Test-Path $envTestFileBackend) { $envTestFile = $envTestFileBackend }
  if ($envTestFile) {
    Get-Content $envTestFile | ForEach-Object {
      $line = $_.Trim()
      if ($line -and -not $line.StartsWith('#') -and $line.Contains('=')) {
        $pair = $line.Split('=', 2)
        $k = $pair[0].Trim()
        $v = $pair[1].Trim().Trim('"').Trim("'")
        if ($k -eq 'TEST_DATABASE_URL' -and $v) {
          $env:TEST_DATABASE_URL = $v
        }
      }
    }
    if ($env:TEST_DATABASE_URL) {
      Write-Host "TEST_DATABASE_URL carregado de $envTestFile" -ForegroundColor DarkYellow
    }
  }
}
if (-not $env:TEST_DATABASE_URL) {
  $backendEnvFile = Join-Path '$base\backend' '.env'
  if (Test-Path $backendEnvFile) {
    Get-Content $backendEnvFile | ForEach-Object {
      $line = $_.Trim()
      if ($line -and -not $line.StartsWith('#') -and $line.StartsWith('DATABASE_URL=')) {
        $raw = $line.Substring('DATABASE_URL='.Length).Trim().Trim('"').Trim("'")
        if ($raw) {
          $db = $raw.Replace('postgresql+psycopg2://', 'postgresql+asyncpg://')
          $db = $db.Replace('postgresql+psycopg://', 'postgresql+asyncpg://')
          if ($db.StartsWith('postgresql://')) {
            $db = $db.Replace('postgresql://', 'postgresql+asyncpg://')
          }
          $env:TEST_DATABASE_URL = $db
        }
      }
    }
    if ($env:TEST_DATABASE_URL) {
      Write-Host "TEST_DATABASE_URL derivado de backend/.env (DATABASE_URL)" -ForegroundColor DarkYellow
    }
  }
}
if (-not $env:TEST_DATABASE_URL) {
  $env:TEST_DATABASE_URL = 'postgresql+asyncpg://postgres:postgres@localhost:5432/nextgen_test'
  Write-Host 'TEST_DATABASE_URL não definido. Usando padrão local: postgresql+asyncpg://postgres:postgres@localhost:5432/nextgen_test' -ForegroundColor DarkYellow
}
Write-Host 'Rodando quality gates (health + policy + smoke)...' -ForegroundColor Yellow
Write-Host 'Aguardando backend subir (10s)...' -ForegroundColor Gray
Start-Sleep -Seconds 10
python ..\scripts\seed_dev.py
python ..\scripts\check_env.py
python ..\scripts\project_health_check.py
python ..\scripts\enforce_test_policy.py
pytest tests\test_visits_flow.py tests\test_visit_schedules_flow.py -q
Write-Host ''
Write-Host 'Acesse: http://localhost:5173' -ForegroundColor Cyan
Write-Host 'Admin:    admin@nextgen.dev / admin123' -ForegroundColor Green
Write-Host 'Gerente:  gerente@nextgen.dev / gerente123' -ForegroundColor Green
Write-Host 'Corretor: corretor1@nextgen.dev / corretor123' -ForegroundColor Green
"@

# Terminal 7 — Mobile Expo (OPCIONAL)
# Descomente o bloco abaixo para abrir automaticamente
# Start-Process powershell -ArgumentList "-NoExit", "-Command", @"
# cd '$base\mobile'
# Write-Host '=== Mobile (Expo) ===' -ForegroundColor Yellow
# if (!(Test-Path '.\node_modules')) { npm install }
# npx expo start
# "@

Write-Host ""
Write-Host "6 janelas abertas:" -ForegroundColor Green
Write-Host "  [1] GamConversao Mock  - porta 8001" -ForegroundColor Gray
Write-Host "  [2] Backend FastAPI    - porta 8000" -ForegroundColor Gray
Write-Host "  [3] Web (Vite)         - porta 5173" -ForegroundColor Gray
Write-Host "  [4] Celery Worker      - 7 filas (roulette,notifications,default,analytics,billing,financing,lgpd)" -ForegroundColor Gray
Write-Host "  [5] Celery Beat        - scheduler" -ForegroundColor Gray
Write-Host "  [6] Seed + Health Check - fecha automaticamente ao concluir" -ForegroundColor Gray
Write-Host ""
Write-Host "Mobile (Expo) comentado - descomente o bloco no final do script se precisar." -ForegroundColor DarkGray
Write-Host "Aguarde o terminal [6] confirmar 'Tudo OK' antes de usar a aplicacao." -ForegroundColor Yellow