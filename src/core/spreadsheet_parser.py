"""
Parser de planilhas (CSV/XLSX) com múltiplas descrições por RP.

Responsável por ler arquivos de entrada onde cada linha possui seu próprio
número de RP e descrição do bem, normalizar os cabeçalhos e devolver itens
estruturados prontos para a criação de um job de incorporação.

Nenhum acesso é feito ao SispatWeb nesta camada: o parser é puro e determinístico.
"""

import csv
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from src.core.rp_parser import parse_rp_input

# Aliases aceitos para reconhecimento automático das colunas
RP_ALIASES = ("rp", "n_rp", "nrp", "patrimonio", "registro", "tombo", "numero")
DESCRIPTION_ALIASES = (
    "descricao", "descrição", "descricao_bem", "especificacao", "especificação",
    "bem", "material", "descricao_material"
)
ORIGEM_ALIASES = ("origem", "orgao", "órgão", "orgao_origem", "orgao de origem")
TERMO_ALIASES = ("ntermo", "termo", "n_termo", "nº termo", "numero termo", "n do termo")
DESTINO_ALIASES = ("destino", "unidade", "unidade_destino", "unidade de destino", "lotacao")


@dataclass
class SpreadsheetItem:
    """Representa um item lido da planilha, já associado à sua descrição."""
    rp: str
    description: str
    origem: Optional[str] = None
    ntermo: Optional[str] = None
    destino: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "rp": self.rp,
            "description": self.description,
            "origem": self.origem,
            "ntermo": self.ntermo,
            "destino": self.destino,
        }


@dataclass
class SpreadsheetParseResult:
    """Resultado completo do parsing, com itens válidos, inválidos e estatísticas."""
    items: List[SpreadsheetItem]
    invalid_rows: List[str]
    detected_columns: Dict[str, Optional[str]]

    @property
    def total_items(self) -> int:
        return len(self.items)

    @property
    def group_count(self) -> int:
        """Quantidade de descrições distintas identificadas."""
        return len({item.description.strip().lower() for item in self.items if item.description.strip()})

    def groups(self) -> Dict[str, List[SpreadsheetItem]]:
        """Agrupa os itens pela descrição normalizada."""
        grouped: Dict[str, List[SpreadsheetItem]] = {}
        for item in self.items:
            key = item.description.strip() or "SEM DESCRIÇÃO"
            grouped.setdefault(key, []).append(item)
        return grouped


def _normalize_header(value) -> str:
    """Normaliza um cabeçalho para comparação (minúsculas, sem acentos/espaços)."""
    if value is None:
        return ""
    text = str(value).strip().lower()
    replacements = {
        "á": "a", "à": "a", "ã": "a", "â": "a", "é": "e", "ê": "e",
        "í": "i", "ó": "o", "ô": "o", "õ": "o", "ú": "u", "ç": "c",
        "º": "", "°": "", ".": "", "-": "_", "/": "_", " ": "_"
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text.strip("_")


def _detect_columns(headers: List[str]) -> Dict[str, Optional[str]]:
    """Mapeia as colunas encontradas para os papéis lógicos (rp, descrição, etc.)."""
    normalized = [_normalize_header(h) for h in headers]

    def find(aliases) -> Optional[str]:
        for alias in aliases:
            norm_alias = _normalize_header(alias)
            for idx, header in enumerate(normalized):
                if header == norm_alias:
                    return headers[idx]
            # Busca parcial como fallback (apenas para aliases com 3+ caracteres,
            # evitando que letras isoladas casem com colunas como "Nome")
            if len(norm_alias) >= 3:
                for idx, header in enumerate(normalized):
                    if norm_alias in header:
                        return headers[idx]
        return None

    return {
        "rp": find(RP_ALIASES),
        "description": find(DESCRIPTION_ALIASES),
        "origem": find(ORIGEM_ALIASES),
        "ntermo": find(TERMO_ALIASES),
        "destino": find(DESTINO_ALIASES),
    }


def _rows_to_result(rows: List[List]) -> SpreadsheetParseResult:
    """Converte linhas já extraídas (com cabeçalho na primeira) em itens estruturados."""
    if not rows:
        return SpreadsheetParseResult(items=[], invalid_rows=[], detected_columns={})

    headers = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    columns = _detect_columns(headers)

    rp_col = columns.get("rp")
    if not rp_col:
        return SpreadsheetParseResult(
            items=[],
            invalid_rows=["Nenhuma coluna de RP/patrimônio reconhecida no cabeçalho."],
            detected_columns=columns
        )

    idx_map = {
        key: (headers.index(header) if header in headers else None)
        for key, header in columns.items() if header
    }

    items: List[SpreadsheetItem] = []
    invalid_rows: List[str] = []

    def cell_value(row, key):
        idx = idx_map.get(key)
        if idx is None or idx >= len(row):
            return None
        val = row[idx]
        if val is None:
            return None
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        return str(val).strip()

    for row_number, row in enumerate(rows[1:], start=2):
        if not any(cell is not None and str(cell).strip() for cell in row):
            continue

        rp_text = cell_value(row, "rp") or ""
        # RPs patrimoniais são numéricos; descarta tokens literais
        parsed_rps = [value for value in parse_rp_input(rp_text) if value.isdigit()]

        if not parsed_rps:
            invalid_rows.append(f"Linha {row_number}: RP vazio ou inválido ('{rp_text}').")
            continue

        description = cell_value(row, "description") or ""
        origem = cell_value(row, "origem")
        ntermo = cell_value(row, "ntermo")
        destino = cell_value(row, "destino")

        for rp in parsed_rps:
            items.append(SpreadsheetItem(
                rp=rp,
                description=description.strip(),
                origem=origem.strip() if origem else None,
                ntermo=ntermo.strip() if ntermo else None,
                destino=destino.strip() if destino else None,
            ))

    return SpreadsheetParseResult(
        items=items,
        invalid_rows=invalid_rows,
        detected_columns=columns
    )


def parse_csv(file_bytes: bytes) -> SpreadsheetParseResult:
    """Faz o parsing de um arquivo CSV com detecção de delimitador e encoding."""
    text = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
        try:
            text = file_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if text is None:
        return SpreadsheetParseResult(
            items=[],
            invalid_rows=["Não foi possível decodificar o arquivo CSV."],
            detected_columns={}
        )

    sample = text[:4096]
    delimiter = None
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        # Fallback: escolhe o delimitador mais comum na amostra
        counts = {d: sample.count(d) for d in (",", ";", "\t")}
        delimiter = max(counts, key=counts.get) if max(counts.values()) > 0 else ","

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = [row for row in reader]
    return _rows_to_result(rows)


def parse_xlsx(file_bytes: bytes, sheet_name: Optional[str] = None) -> SpreadsheetParseResult:
    """Faz o parsing de um arquivo XLSX usando openpyxl."""
    try:
        from openpyxl import load_workbook
    except ImportError:
        return SpreadsheetParseResult(
            items=[],
            invalid_rows=["A dependência 'openpyxl' não está instalada para leitura de .xlsx."],
            detected_columns={}
        )

    try:
        workbook = load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
        sheet = workbook[sheet_name] if sheet_name else workbook.active
        rows = [list(row) for row in sheet.iter_rows(values_only=True)]
        workbook.close()
        return _rows_to_result(rows)
    except Exception as e:
        return SpreadsheetParseResult(
            items=[],
            invalid_rows=[f"Falha ao ler planilha: {e}"],
            detected_columns={}
        )


def parse_spreadsheet(file_bytes: bytes, filename: str, sheet_name: Optional[str] = None) -> SpreadsheetParseResult:
    """Despacha o parsing conforme a extensão do arquivo."""
    suffix = Path(filename or "").suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        return parse_xlsx(file_bytes, sheet_name=sheet_name)
    if suffix == ".csv":
        return parse_csv(file_bytes)
    # Tenta XLSX e, se falhar, CSV
    result = parse_xlsx(file_bytes, sheet_name=sheet_name)
    if result.items or not result.invalid_rows:
        return result
    return parse_csv(file_bytes)
