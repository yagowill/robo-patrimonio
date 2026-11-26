"""
Testes unitários para o módulo de criptografia de credenciais em repouso.
"""

from src.core.crypto import encrypt_secret, decrypt_secret


def test_encrypt_and_decrypt_success():
    secret = "MinhaSenhaSuperSecreta@123"
    encrypted = encrypt_secret(secret)

    # Garante que a senha não está em texto claro
    assert encrypted != secret
    assert secret not in encrypted

    # Garante integridade na descriptografia
    decrypted = decrypt_secret(encrypted)
    assert decrypted == secret


def test_empty_string_handling():
    assert encrypt_secret("") == ""
    assert decrypt_secret("") == ""


def test_different_secrets_yield_different_ciphertexts():
    enc1 = encrypt_secret("senha1")
    enc2 = encrypt_secret("senha2")
    assert enc1 != enc2
    assert decrypt_secret(enc1) == "senha1"
    assert decrypt_secret(enc2) == "senha2"
