# Desvios documentados — NextGen Imob

Registro de diferenças entre especificações dos prompts e o código real.

---

## CAMPOS REAIS DOS MODELOS (descobertos durante LGPD_Compliance)

| Modelo | Campo no prompt | Campo real no código | Observação |
|--------|-----------------|----------------------|------------|
| `Lead` | `email`, `phone` em claro | `email_encrypted`, `phone_encrypted` | Fernet desde Fase 0 |
| `Lead` | — | `cpf_encrypted` | Campo de CPF também criptografado |
| `Lead` | — | `notes` | Campo de notas do lead — anonimizado no LGPD |
| `LeadInteraction` | `interaction_type` | `channel` | Nome real do campo |
| `LeadInteraction` | `transcription` | `transcription_text` | Nome real do campo |
| `LeadInteraction` | — | `audio_url` | URL do áudio — limpa na anonimização |
| `Customer` (checagem LGPD) | só `lead_id` | `lead_id` + `tenant_id` + `deleted_at IS NULL` | Multi-tenant correto |

---

## Notas

- Em **PowerShell**, evite `python -c` com strings SQL multilinha; usar `python scripts/verify_lgpd_tables.py` ou ficheiros `.py` dedicados.
- Migration **0026** cria `consent_logs` e `lgpd_requests` sem ENUM `consent_type_enum` (tipos são `VARCHAR`).

## Índices Vol. 6 §4.4 (migration `0027`)

| Especificação | Implementação |
|---------------|----------------|
| `roulette_assignments` com `created_at` | Tabela usa **`assigned_at`** — índice `idx_roulette_assignments_lead_status_created` em `(lead_id, status, assigned_at DESC)`. |
| `gamification_events` | **Tabela inexistente** no repositório — índice omitido; comentário na migration para criar quando a tabela existir. |
| `CREATE INDEX CONCURRENTLY` | Migration usa **`CREATE INDEX IF NOT EXISTS`** dentro da transação Alembic (adequado a dev/staging). Em produção com volume alto, rodar variantes `CONCURRENTLY` manualmente fora de transação. |
