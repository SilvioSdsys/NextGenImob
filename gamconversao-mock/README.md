# GamConversao Mock — Dev Only

Mini servidor de autenticação para desenvolvimento local.
Emite JWTs RS256 aceitos pelo backend NextGen sem precisar do GamConversao real.

## Primeira execução

```bash
pip install -r requirements.txt
uvicorn main:app --port 8001 --reload
```

Na primeira execução, `private_key.pem` e `public_key.pem` são gerados automaticamente.

## Copiar a chave pública para o backend

Acessar http://localhost:8001/api/v1/public-key e copiar o campo `public_key`.
Colar em `backend/.env` como:

```
GAMCONVERSAO_PUBLIC_KEY="-----BEGIN PUBLIC KEY-----\n<conteúdo>\n-----END PUBLIC KEY-----"
```

**Atenção:** substituir quebras de linha reais por `\n` literal dentro das aspas duplas.

## Usuários disponíveis

| Email                    | Senha       | Role    | user_id |
|--------------------------|-------------|---------|---------|
| admin@nextgen.dev        | admin123    | admin   | 1       |
| gerente@nextgen.dev      | gerente123  | manager | 2       |
| corretor1@nextgen.dev    | corretor123 | broker  | 3       |
| corretor2@nextgen.dev    | corretor123 | broker  | 4       |
| corretor3@nextgen.dev    | corretor123 | broker  | 5       |
| corretor4@nextgen.dev    | corretor123 | broker  | 6       |
