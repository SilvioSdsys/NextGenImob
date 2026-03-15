"""
Gera (uma vez) o par RSA-2048 e salva em arquivos locais.
Se os arquivos já existem, carrega sem regerar.
IMPORTANTE: nunca deletar private_key.pem enquanto houver tokens válidos em uso.
"""
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

PRIVATE_KEY_FILE = Path(__file__).resolve().parent / "private_key.pem"
PUBLIC_KEY_FILE = Path(__file__).resolve().parent / "public_key.pem"


def get_or_create_keypair() -> tuple[bytes, bytes]:
    if PRIVATE_KEY_FILE.exists() and PUBLIC_KEY_FILE.exists():
        return PRIVATE_KEY_FILE.read_bytes(), PUBLIC_KEY_FILE.read_bytes()

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    PRIVATE_KEY_FILE.write_bytes(private_pem)
    PUBLIC_KEY_FILE.write_bytes(public_pem)
    print(f"✅ Par RSA-2048 gerado: {PRIVATE_KEY_FILE}, {PUBLIC_KEY_FILE}")
    return private_pem, public_pem


PRIVATE_KEY_PEM, PUBLIC_KEY_PEM = get_or_create_keypair()
