# Checklist de Segurança — Fase 0

| # | Item | Status | Observação / Correção |
|---|------|--------|------------------------|
| 1 | Nenhuma credencial hardcoded no código (backend/app/) | ✅ OK | Uso de `config()` (python-decouple) para todas as variáveis sensíveis; nenhum literal de senha/chave no código. |
| 2 | .env no .gitignore e .env.example versionado | ✅ OK | `.gitignore` contém `.env`, `.env.local`, `.env.*.local`. `.env.example` não está no .gitignore e está versionado. |
| 3 | Nenhum create_all() em backend/app/ | ✅ OK | Apenas comentário em `main.py`; criação de tabelas somente via Alembic. |
| 4 | tenant_id presente em todos os modelos (backend/app/models/) | ✅ OK | BaseModel define `tenant_id`; Development, Unit, Lead, LeadInteraction herdam. Tenant é exceção (tabela de inquilinos). |
| 5 | Lead: email_encrypted, phone_encrypted, cpf_encrypted (nunca plaintext) | ✅ OK | Modelo Lead usa apenas `email_encrypted`, `phone_encrypted`, `cpf_encrypted`; sem campos em plaintext. |
| 6 | Nenhum localStorage em web/src/ | ✅ OK | Nenhuma ocorrência de `localStorage` em web/src; auth usa Zustand em memória. |
| 7 | CORS sem wildcard (*) em backend/app/main.py | ✅ OK | `allow_origins=settings.CORS_ORIGINS` (lista explícita); sem `"*"`. |
| 8 | Rate limiting configurado nos endpoints críticos | ❌ FALHOU | Limiter e exception handler estão em `main.py`, mas nenhuma rota usa `@limiter.limit()`. **Correção:** Ao criar endpoints críticos (login, API autenticada), aplicar `@limiter.limit("ex.: 100/minute")` nas rotas; usar o limiter de `app.state.limiter` (ex.: via dependency ou `Request`). |
| 9 | Soft delete (deleted_at) em todos os modelos | ❌ FALHOU | BaseModel tem `deleted_at`; **Tenant** não tem. **Correção:** Adicionar coluna `deleted_at` no modelo Tenant e migration correspondente, ou documentar Tenant como exceção (entidade de sistema). |
| 10 | SQLAlchemy 2.x style — nenhum db.query() em backend/app/ | ✅ OK | Nenhuma ocorrência de `.query()`; uso de `select()`/engine/session no estilo 2.x. |
| 11 | Celery com max_retries e task_acks_late=True | ✅ OK | `celery_app.conf` tem `task_acks_late=True`, `task_max_retries=3`, `task_default_retry_delay=60`. |
| 12 | WebSocket com autenticação JWT | ➖ N/A | Não há WebSocket no backend. Quando implementar, validar JWT no handshake e rejeitar conexões sem token válido. |
| 13 | Logs sem dados pessoais (email/CPF/telefone) | ✅ OK | Nenhum `log.`/`print`/`logger.` em backend/app que exiba PII; sem log de payloads com dados sensíveis. |
| 14 | HTTPS configurado no Nginx | ❌ FALHOU | `nginx.conf` só tem `listen 80`; não há `listen 443` nem blocos `ssl_*`. **Correção:** Em produção, adicionar `listen 443 ssl`, `ssl_certificate`, `ssl_certificate_key`, e redirecionar HTTP→HTTPS se desejado. |
| 15 | Pool de conexões configurado (pool_size e max_overflow) | ✅ OK | `config.py` define `DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=20`; `database.py` usa no `create_engine()`. |
| 16 | Health check verifica banco, Redis, GamConversao e S3 | ✅ OK | `health.py` verifica database (SELECT 1), redis (PING), gamconversao (GET .../health), storage (S3 ListObjectsV2). |
| 17 | Migrations apenas additive (sem DROP) | ✅ OK | O **upgrade()** da migration inicial só cria objetos (tabelas, tipos, índices, triggers). O **downgrade()** contém DROP apenas para rollback; política “apenas additive” refere-se ao caminho de upgrade. |
| 18 | .env.example documentado com todas as variáveis | ✅ OK | Raiz `.env.example` contém todas as variáveis usadas em `config.py`: DATABASE_URL, DB_*, REDIS_*, CELERY_*, GAMCONVERSAO_*, AWS_*, ENCRYPTION_KEY, CORS_ORIGINS, ENVIRONMENT. |

---

**Resumo:** 14 ✅ OK | 3 ❌ FALHOU | 1 ➖ N/A

**Ações recomendadas:** (8) Aplicar rate limit nos endpoints críticos quando existirem; (9) Adicionar `deleted_at` em Tenant ou documentar exceção; (14) Configurar HTTPS no Nginx em produção.
