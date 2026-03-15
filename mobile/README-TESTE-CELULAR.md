# Testar o app no celular (mesma rede Wi‑Fi)

## Este projeto usa Development Build (expo-dev-client)

O app **não** usa Expo Go. Você instala **uma versão do app** no celular (development build); essa versão abre e carrega o código do seu PC quando você roda `npx expo start`.

---

## QR code na primeira instalação

Na primeira vez, você só precisa **rodar o app (build)** e usar o **QR code** que aparece ao rodar `npx expo start` (ou ao carregar o projeto). O app no celular escaneia esse QR e passa a carregar o código do seu PC — **não precisa configurar IP** para essa parte (conexão com o servidor de desenvolvimento).

O **IP no `.env`** é para outra coisa: o app no celular precisar **chamar o backend (8000) e o mock (8001)**. No emulador, `localhost` costuma funcionar. No **celular físico**, o app roda no aparelho, então `localhost` seria o próprio celular — por isso, em dispositivo real, coloque no `.env` o IP do seu PC para as APIs funcionarem (login, leads, etc.). Resumindo: **QR code** = carregar o app; **IP no .env** = só necessário quando for testar no celular físico e usar login/dados.

---

## Preciso gerar outra instalação (build)?

**Não**, para a maioria dos testes no dia a dia:

- Trocar **IP no `.env`**, alterar **telas, APIs, lógica em JS/TS** → **não** precisa gerar nova instalação. Só rodar `npx expo start` e abrir o app já instalado no celular.

**Sim**, só quando você mudar algo **nativo**:

- Alterar **plugins no `app.json`** (ex.: expo-notifications, expo-av)
- Adicionar/remover **bibliotecas nativas**
- Mudar **package** (Android) ou **bundleIdentifier** (iOS)

Aí você gera um novo build e instala de novo no celular (veja seção “Se ainda não tiver o app instalado no celular” abaixo).

---

## 1. Descobrir o IP do seu PC na rede

- **Windows (PowerShell):** `ipconfig` e use o **IPv4** do adaptador Wi‑Fi (ex.: 192.168.1.100).
- **Mac/Linux:** `ifconfig` ou `ip addr` e use o IP do Wi‑Fi.

O celular precisa estar na **mesma rede Wi‑Fi** que o PC.

---

## 2. Configurar o mobile para usar esse IP

No projeto, abra **`mobile/.env`** e troque `localhost` pelo IP do passo 1:

```env
EXPO_PUBLIC_API_BASE_URL=http://SEU_IP_AQUI:8000/api/v1
EXPO_PUBLIC_GAMCONVERSAO_URL=http://SEU_IP_AQUI:8001/api/v1
EXPO_PUBLIC_ENV=development
```

Exemplo: se o IP for 192.168.1.100:

```env
EXPO_PUBLIC_API_BASE_URL=http://192.168.1.100:8000/api/v1
EXPO_PUBLIC_GAMCONVERSAO_URL=http://192.168.1.100:8001/api/v1
EXPO_PUBLIC_ENV=development
```

Salve o arquivo.

---

## 3. Subir backend e mock no PC

Em terminais separados, na pasta do projeto:

**Terminal 1 – Backend (porta 8000):**
```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 – GamConversao mock (porta 8001):**
```bash
cd gamconversao-mock
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

O `--host 0.0.0.0` faz o servidor aceitar conexões da rede (incluindo do celular).

---

## 4. Liberar as portas no firewall (se o celular não conectar)

O celular precisa alcançar o PC em duas coisas:
- **Portas 8084 (e às vezes 8081)** → servidor do Metro/Expo (carregar o app). Se der "failed to connect to ... port 8084", é firewall.
- **Portas 8000 e 8001** → backend e mock (login e dados).

No **Windows**, abra o PowerShell **como Administrador** e rode:

```powershell
# Metro/Expo (carregar o app no celular)
New-NetFirewallRule -DisplayName "Expo Metro 8084" -Direction Inbound -Protocol TCP -LocalPort 8084 -Action Allow
New-NetFirewallRule -DisplayName "Expo Metro 8081" -Direction Inbound -Protocol TCP -LocalPort 8081 -Action Allow

# Backend e mock (APIs)
New-NetFirewallRule -DisplayName "NextGen Backend 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
New-NetFirewallRule -DisplayName "NextGen Mock 8001" -Direction Inbound -Protocol TCP -LocalPort 8001 -Action Allow
```

Ou pela interface: “Firewall do Windows com Segurança Avançada” → Regras de Entrada → Nova Regra → Porta → TCP → 8084, 8081, 8000, 8001 → Permitir.

---

## 5. Rodar o app e abrir no celular

Na pasta do mobile:

```bash
cd mobile
npx expo start
```

- **Se você já tem o app (development build) instalado no celular:** abra esse app. Ele vai conectar ao servidor de desenvolvimento (o mesmo PC onde rodou `npx expo start`) e carregar o código. Use a opção "Enter URL manually" se pedir e digite a URL que aparecer no terminal (ex.: `exp://192.168.1.100:8081`), ou escaneie o QR code se o dev client oferecer essa opção.
- **Se ainda não tem o app instalado no celular**, veja a seção abaixo.

---

## Se ainda não tiver o app instalado no celular

É preciso **instalar o development build uma vez** no aparelho.

**Android (celular conectado por USB):**

```bash
cd mobile
npx expo run:android
```

Isso compila e instala o app no celular. Depois, para desenvolver, use `npx expo start` e abra esse app no celular.

**Android (gerar APK para instalar sem USB):** use EAS Build (requer conta Expo): `eas build --profile development --platform android` e instale o APK no celular.

**iOS:** precisa de Mac com Xcode: `npx expo run:ios --device` (celular conectado e configurado no Xcode).

---

## Resumo rápido

1. Pegar o IP do PC (ex.: 192.168.1.100).
2. Colocar esse IP em `mobile/.env` em `EXPO_PUBLIC_API_BASE_URL` e `EXPO_PUBLIC_GAMCONVERSAO_URL`.
3. Subir backend e mock com `--host 0.0.0.0`.
4. Se precisar, liberar as portas 8000 e 8001 no firewall.
5. Celular na mesma Wi‑Fi → `npx expo start` → abrir o **app já instalado** no celular (development build). Se for a primeira vez nesse celular, instale antes com `npx expo run:android` (Android) ou gerando/instalando um build de desenvolvimento.

**Não é necessário gerar nova instalação** só para mudar IP ou código JS/TS. Só gere novo build se mudar plugins nativos ou dependências nativas.
