"""
Testes unitários do parser de planilhas CSV/XLSX com múltiplas descrições.
"""

import io
from src.core.spreadsheet_parser import (
    parse_csv,
    parse_spreadsheet,
    parse_xlsx,
)


def test_parse_csv_with_multiple_descriptions():
    content = (
        "RP;Descrição\n"
        "1001;CADEIRA GIRATORIA\n"
        "1002;CADEIRA GIRATORIA\n"
        "2001;MICROCOMPUTADOR CORE I5\n"
        "3001;MESA DE ESCRITORIO\n"
    )
    result = parse_csv(content.encode("utf-8"))

    assert result.total_items == 4
    assert result.group_count == 3
    assert [item.rp for item in result.items] == ["1001", "1002", "2001", "3001"]
    assert result.items[0].description == "CADEIRA GIRATORIA"
    assert result.items[2].description == "MICROCOMPUTADOR CORE I5"
    assert result.invalid_rows == []


def test_parse_csv_with_aliases_and_optional_columns():
    content = (
        "Tombo,Especificação,Órgão,Nº Termo,Unidade\n"
        "10,AR CONDICIONADO,FISP,001/2026,UNIDADE DE PATRIMONIO\n"
        "11,AR CONDICIONADO,FISP,001/2026,UNIDADE DE PATRIMONIO\n"
    )
    result = parse_csv(content.encode("utf-8-sig"))

    assert result.total_items == 2
    assert result.group_count == 1
    assert result.items[0].origem == "FISP"
    assert result.items[0].ntermo == "001/2026"
    assert result.items[0].destino == "UNIDADE DE PATRIMONIO"


def test_parse_csv_range_expands_with_same_description():
    content = "RP;Descrição\n100:103;CADEIRA\n"
    result = parse_csv(content.encode("utf-8"))

    assert [item.rp for item in result.items] == ["100", "101", "102", "103"]
    assert all(item.description == "CADEIRA" for item in result.items)
    assert result.group_count == 1


def test_parse_csv_reports_invalid_rows():
    content = "RP;Descrição\n;\nABC;SEM RP VALIDO\n200;VALIDO\n"
    result = parse_csv(content.encode("utf-8"))

    assert result.total_items == 1
    assert result.items[0].rp == "200"
    assert len(result.invalid_rows) >= 1


def test_parse_csv_without_rp_column_returns_error():
    result = parse_csv("Nome;Valor\nItem;123\n".encode("utf-8"))
    assert result.items == []
    assert "coluna de RP" in result.invalid_rows[0]


def test_parse_xlsx_with_multiple_descriptions():
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["RP", "Descrição"])
    sheet.append([500, "IMPRESSORA LASER"])
    sheet.append([501, "IMPRESSORA LASER"])
    sheet.append([600, "NOTEBOOK I7"])

    buffer = io.BytesIO()
    workbook.save(buffer)

    result = parse_xlsx(buffer.getvalue())

    assert result.total_items == 3
    assert result.group_count == 2
    assert result.items[0].rp == "500"  # float do Excel convertido para int
    assert result.items[2].description == "NOTEBOOK I7"


def test_parse_spreadsheet_dispatches_by_extension():
    content = "RP,Descrição\n700,MESA\n"
    result = parse_spreadsheet(content.encode("utf-8"), "entrada.csv")
    assert result.total_items == 1
    assert result.items[0].rp == "700"
