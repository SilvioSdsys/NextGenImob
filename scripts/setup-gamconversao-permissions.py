"""
Registra permissões no GamConversao (localhost:8001).
Se o GamConversao não estiver disponível, loga cada permissão como "skipped" ou "error"
e continua — não trava.
Uso: python scripts/setup-gamconversao-permissions.py
     (rode da raiz do projeto; carrega .env do backend ou da raiz)
"""
import os
import sys
from pathlib import Path

# Carrega .env da raiz ou do backend
ROOT = Path(__file__).resolve().parents[1]
for env_path in [ROOT / ".env", ROOT / "backend" / ".env"]:
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, _, v = line.partition("=")
                    k, v = k.strip(), v.strip()
                    if v.startswith('"') and v.endswith('"'):
                        v = v[1:-1].replace("\\n", "\n")
                    os.environ.setdefault(k, v)
        break

try:
    import httpx
except ImportError:
    print("Instale httpx: pip install httpx", file=sys.stderr)
    sys.exit(1)

_raw_url = os.environ.get("GAMCONVERSAO_API_URL", "http://localhost:8001/api/v1")
# Em execução local, se a URL for do Docker (gamconversao), usar localhost
if "gamconversao" in _raw_url:
    _raw_url = _raw_url.replace("gamconversao", "localhost")
GAMCONVERSAO_API_URL = _raw_url.rstrip("/")
GAMCONVERSAO_ADMIN_TOKEN = os.environ.get("GAMCONVERSAO_ADMIN_TOKEN", "")
TIMEOUT = 5.0

# Permissões que o NextGen Imob usa
PERMISSIONS = [
    ("leads:read", "Visualizar leads"),
    ("leads:write", "Criar/editar leads"),
    ("developments:read", "Visualizar empreendimentos"),
    ("developments:write", "Criar/editar empreendimentos"),
    ("units:read", "Visualizar unidades"),
    ("units:write", "Criar/editar unidades"),
    ("lead_interactions:read", "Visualizar interações"),
    ("lead_interactions:write", "Registrar interações"),
    ("reports:read", "Visualizar relatórios"),
    ("admin:tenants", "Administrar inquilinos"),
]


def setup_permissions() -> None:
    if not GAMCONVERSAO_ADMIN_TOKEN:
        print("GAMCONVERSAO_ADMIN_TOKEN não definido. Use .env ou export.", file=sys.stderr)
        for name, _ in PERMISSIONS:
            print(f"  {name}: skipped (no token)")
        return

    # Endpoint típico de registro de permissões (ajuste se o GamConversao usar outro)
    url = f"{GAMCONVERSAO_API_URL}/admin/permissions"
    headers = {"Authorization": f"Bearer {GAMCONVERSAO_ADMIN_TOKEN}", "Content-Type": "application/json"}

    for name, description in PERMISSIONS:
        try:
            r = httpx.post(
                url,
                json={"name": name, "description": description},
                headers=headers,
                timeout=TIMEOUT,
            )
            if r.is_success:
                print(f"  {name}: ok")
            else:
                print(f"  {name}: error (HTTP {r.status_code}) {r.text[:80]!r}")
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.TimeoutException) as e:
            print(f"  {name}: skipped (GamConversao indisponível: {e!r})")
        except Exception as e:
            print(f"  {name}: error ({e})")


if __name__ == "__main__":
    print("Setup GamConversao permissions")
    print(f"  API: {GAMCONVERSAO_API_URL}")
    setup_permissions()
    print("Concluído.")
