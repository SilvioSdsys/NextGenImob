# Abre os terminais necessários para desenvolvimento NextGen Imob (Web + Backend + Mock + opcional Mobile/Celery)
# Uso: .\scripts\abrir-terminais-dev.ps1
# Ou: powershell -ExecutionPolicy Bypass -File .\scripts\abrir-terminais-dev.ps1

$base = $PSScriptRoot + "\.."
$base = (Resolve-Path $base).Path

Write-Host "Base: $base" -ForegroundColor Cyan
Write-Host "Abrindo terminais..." -ForegroundColor Green

# Terminal 1 — GamConversao Mock (8001)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$base\gamconversao-mock'; Write-Host '=== GamConversao Mock (porta 8001) ===' -ForegroundColor Yellow; uvicorn main:app --host 0.0.0.0 --port 8001 --reload"

Start-Sleep -Seconds 1

# Terminal 2 — Backend FastAPI (8000)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$base\backend'; Write-Host '=== Backend NextGen (porta 8000) ===' -ForegroundColor Yellow; uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

Start-Sleep -Seconds 1

# Terminal 3 — Web Vite (5173/5174)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$base\web'; Write-Host '=== Web (Vite) ===' -ForegroundColor Yellow; npm run dev"

Start-Sleep -Seconds 1

# Terminal 4 — Mobile Expo (opcional)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$base\mobile'; Write-Host '=== Mobile (Expo) ===' -ForegroundColor Yellow; npx expo start"

Start-Sleep -Seconds 1

# Terminal 5 — Celery Worker (opcional)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$base\backend'; Write-Host '=== Celery Worker ===' -ForegroundColor Yellow; celery -A app.workers.celery_app worker -Q roulette,notifications,default -c 4"

Write-Host "`n5 janelas abertas: Mock, Backend, Web, Mobile, Celery." -ForegroundColor Green
Write-Host "Aguarde o Backend e o Mock subirem antes de usar a Web (login)." -ForegroundColor Gray
