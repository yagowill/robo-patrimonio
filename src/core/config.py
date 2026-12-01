"""
Configurações globais da aplicação.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
EVIDENCE_DIR = DATA_DIR / "evidence"

# Garante que os diretórios necessários existem
DATA_DIR.mkdir(parents=True, exist_ok=True)
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

# URL do banco de dados SQLite principal
DEFAULT_DB_PATH = BASE_DIR / "sispat_data.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")

# Chave mestra para criptografia de credenciais
MASTER_ENCRYPTION_KEY = os.getenv("MASTER_ENCRYPTION_KEY", "robo_patrimonio_default_dev_master_key_2026")

# Autenticação web (usuário administrador inicial e sessões)
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
SESSION_COOKIE_NAME = os.getenv("SESSION_COOKIE_NAME", "sispat_session")
SESSION_TTL_HOURS = int(os.getenv("SESSION_TTL_HOURS", "8"))
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() in ("true", "1", "yes")
INVITE_TTL_HOURS = int(os.getenv("INVITE_TTL_HOURS", "72"))

# Origens permitidas para CORS (separadas por vírgula)
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:8000,http://127.0.0.1:8000"
    ).split(",")
    if origin.strip()
]

# Configurações do Playwright
PLAYWRIGHT_HEADLESS = os.getenv("PLAYWRIGHT_HEADLESS", "true").lower() in ("true", "1", "yes")
PLAYWRIGHT_DEFAULT_TIMEOUT_MS = int(os.getenv("PLAYWRIGHT_DEFAULT_TIMEOUT_MS", "30000"))

# URLs dos portais
GOV_DIGITAL_URL = os.getenv(
    "GOV_DIGITAL_URL",
    "https://www.sistemas.pa.gov.br/governodigital/public/main/index.xhtml"
)
SISPAT_URL = os.getenv(
    "SISPAT_URL",
    "https://www.sistemas.pa.gov.br/sispat"
)
SISPAT_RECEBER_URL = os.getenv(
    "SISPAT_RECEBER_URL",
    "https://www.sistemas.pa.gov.br/sispat/movimentacao_bem/recebimento/recebimento_termo_bem_interno_operacional_lista.seam"
)
SISPAT_INCORPORAR_URL = os.getenv(
    "SISPAT_INCORPORAR_URL",
    "https://www.sistemas.pa.gov.br/sispat/incorporar_bem/incorporar_bem_destinado_ao_orgao_lista.seam"
)
