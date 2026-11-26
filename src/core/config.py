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
