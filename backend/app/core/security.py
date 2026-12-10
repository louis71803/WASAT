"""Fernet symmetric encryption and secret masking utilities for W.A.S.A.T."""

import base64
import hashlib
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.database import get_active_db_path


def _derive_fernet_key(raw_secret: str) -> bytes:
    """Convert a valid Fernet key or arbitrary passphrase into a 32-byte urlsafe base64 key."""
    candidate = raw_secret.strip().encode("utf-8")
    try:
        Fernet(candidate)
        return candidate
    except (ValueError, TypeError):
        digest = hashlib.sha256(candidate).digest()
        return base64.urlsafe_b64encode(digest)


def _get_or_create_key_file(db_path: Path) -> bytes:
    """Load or generate a local Fernet key alongside the SQLite database file."""
    key_file = db_path.parent / ".wasat_secret.key"
    key_file.parent.mkdir(parents=True, exist_ok=True)
    if key_file.exists():
        stored = key_file.read_text(encoding="utf-8").strip()
        if stored:
            return _derive_fernet_key(stored)
    generated = Fernet.generate_key()
    key_file.write_text(generated.decode("utf-8"), encoding="utf-8")
    return generated


def get_fernet() -> Fernet:
    """Return a configured Fernet cipher instance."""
    settings = get_settings()
    if settings.wasat_secret_key.strip():
        key = _derive_fernet_key(settings.wasat_secret_key)
    else:
        key = _get_or_create_key_file(get_active_db_path())
    return Fernet(key)


def encrypt_secret(plain_text: str) -> str:
    """Encrypt a sensitive string using Fernet symmetric encryption."""
    if not plain_text:
        return ""
    cipher = get_fernet()
    return cipher.encrypt(plain_text.encode("utf-8")).decode("utf-8")


def decrypt_secret(cipher_text: str) -> str:
    """Decrypt a Fernet-encrypted token, returning empty string if invalid or empty."""
    if not cipher_text:
        return ""
    cipher = get_fernet()
    try:
        return cipher.decrypt(cipher_text.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""


def mask_secret(secret: str) -> str:
    """Mask an API key or PAT for safe API display (e.g., 'sk-****1234')."""
    cleaned = secret.strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 6:
        return "****"
    prefix = "sk-" if cleaned.startswith("sk-") else cleaned[:2]
    suffix = cleaned[-4:]
    return f"{prefix}****{suffix}"


def is_masked_secret(value: str) -> bool:
    """Check whether a string is a masked placeholder that should not overwrite stored secrets."""
    return "****" in value
