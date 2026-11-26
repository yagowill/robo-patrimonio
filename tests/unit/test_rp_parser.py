"""
Testes unitários para o parser e normalizador de RPs (Patrimônios).
"""

from src.core.rp_parser import parse_rp_input


def test_parse_empty_or_whitespace():
    assert parse_rp_input("") == []
    assert parse_rp_input("   ") == []
    assert parse_rp_input("\n\n\t") == []


def test_parse_single_item():
    assert parse_rp_input("12345") == ["12345"]
    assert parse_rp_input("  9876  ") == ["9876"]


def test_parse_range_sequence():
    assert parse_rp_input("100:104") == ["100", "101", "102", "103", "104"]
    assert parse_rp_input("50:50") == ["50"]
    assert parse_rp_input("10:8") == ["10", "9", "8"]


def test_parse_comma_separated():
    result = parse_rp_input("100, 200, 300,400")
    assert result == ["100", "200", "300", "400"]


def test_parse_multiline_input():
    multiline = "1001\n1002\n\n1003\n"
    assert parse_rp_input(multiline) == ["1001", "1002", "1003"]


def test_parse_mixed_formats():
    mixed = "100:102, 105\n106:107 108"
    expected = ["100", "101", "102", "105", "106", "107", "108"]
    assert parse_rp_input(mixed) == expected


def test_parse_deduplication_preserves_order():
    duplicated = "100, 101, 100, 102, 101:103"
    expected = ["100", "101", "102", "103"]
    assert parse_rp_input(duplicated) == expected
