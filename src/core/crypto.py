"""
Módulo de criptografia para armazenamento seguro de credenciais em repouso.
Utiliza Fernet (AES-128 no modo CBC com autenticação HMAC-SHA256) da biblioteca cryptography.
A chave mestra é obtida via variável de ambiente MASTER_ENCRYPTION_KEY.
"""

import base64
import hashlib
import os
from cryptography.fernet import Fernet


def _get_encryption_key() -> bytes:
    """
    Obtém ou deriva uma chave Fernet válida de 32 bytes codificada em urlsafe base64
    a partir da variável de ambiente MASTER_ENCRYPTION_KEY.
    """
    raw_key = os.getenv("MASTER_ENCRYPTION_KEY", "robo_patrimonio_default_dev_master_key_2026")
    # Deriva um hash SHA-256 de 32 bytes determinístico a partir da chave configurada
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_secret(secret_text: str) -> str:
    """
    Criptografa uma string de texto em texto seguro base64.
    """
    if not secret_text:
        return ""
    cipher = Fernet(_get_encryption_key())
    encrypted = cipher.encrypt(secret_text.encode("utf-8"))
    return encrypted.decode("utf-8")


def decrypt_secret(encrypted_text: str) -> str:
    """
    Descriptografa uma string cifrada e retorna o texto original.
    """
    if not encrypted_text:
        return ""
    cipher = Fernet(_get_encryption_key())
    decrypted = cipher.decrypt(encrypted_text.encode("utf-8"))
    return decrypted.decode("utf-8")
