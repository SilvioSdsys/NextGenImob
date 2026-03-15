"""
TypeDecorator Fernet para campos sensíveis (email, phone, cpf).
MVP: chave global ENCRYPTION_KEY. Futuro: chave por tenant (ENCRYPTION_KEYS[tenant_id]).
Armazena como BYTEA no PostgreSQL (LargeBinary). Para compatibilidade com colunas TEXT
existentes, use EncryptedTextField que grava em base64.
"""
import base64
from typing import Any, Optional

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Text, TypeDecorator
from sqlalchemy.engine import Dialect

from app.core.config import settings


def _get_fernet() -> Fernet:
    key = settings.ENCRYPTION_KEY
    if isinstance(key, str) and len(key) >= 32:
        key = key.encode() if isinstance(key, str) else key
    return Fernet(key)


def encrypt_value(value: Optional[str]) -> Optional[str]:
    """
    Criptografa valor para armazenamento (mesmo formato que EncryptedField).
    Usado pelo webhook para persistir e para deduplicação (comparar encrypted).
    """
    if value is None or not str(value).strip():
        return None
    try:
        f = _get_fernet()
        encrypted = f.encrypt(str(value).strip().encode("utf-8"))
        return base64.b64encode(encrypted).decode("ascii")
    except Exception:
        return None


def decrypt_value(value: Optional[str]) -> Optional[str]:
    """
    Descriptografa valor armazenado em base64 (formato usado por encrypt_value).
    Usado em reveal_contact para retornar email/phone em claro durante 30s.
    """
    if value is None or not str(value).strip():
        return None
    try:
        f = _get_fernet()
        raw = base64.b64decode(value.encode("ascii"))
        return f.decrypt(raw).decode("utf-8")
    except (InvalidToken, ValueError, TypeError):
        return None


class EncryptedField(TypeDecorator[Optional[str]]):
    """
    TypeDecorator que criptografa/descriptografa com Fernet.
    Armazena como TEXT em base64 (compatível com colunas TEXT existentes).
    Chave global ENCRYPTION_KEY do .env (MVP).
    """

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Optional[str], dialect: Dialect) -> Optional[str]:
        if value is None:
            return None
        try:
            f = _get_fernet()
            encrypted = f.encrypt(value.encode("utf-8"))
            return base64.b64encode(encrypted).decode("ascii")
        except Exception:
            return None

    def process_result_value(self, value: Optional[str], dialect: Dialect) -> Optional[str]:
        if value is None:
            return None
        try:
            f = _get_fernet()
            raw = base64.b64decode(value.encode("ascii"))
            return f.decrypt(raw).decode("utf-8")
        except (InvalidToken, ValueError, TypeError):
            return None


class EncryptedByteaField(TypeDecorator[Optional[str]]):
    """
    TypeDecorator Fernet armazenando como BYTEA (LargeBinary).
    Use em novas tabelas/colunas; para colunas TEXT existentes use EncryptedField.
    """

    impl = Text  # mantemos Text para não quebrar migrations existentes; pode ser LargeBinary em novo schema
    cache_ok = True

    def process_bind_param(self, value: Optional[str], dialect: Dialect) -> Any:
        if value is None:
            return None
        try:
            f = _get_fernet()
            return f.encrypt(value.encode("utf-8"))
        except Exception:
            return None

    def process_result_value(self, value: Any, dialect: Dialect) -> Optional[str]:
        if value is None:
            return None
        try:
            f = _get_fernet()
            if isinstance(value, str):
                raw = base64.b64decode(value.encode("ascii"))
            else:
                raw = bytes(value)
            return f.decrypt(raw).decode("utf-8")
        except (InvalidToken, ValueError, TypeError):
            return None
