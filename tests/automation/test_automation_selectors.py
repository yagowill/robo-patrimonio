"""
Testes de automação com fixtures HTML locais e seletores do Playwright.
Valida locators sem tocar na rede ou no portal de produção do SispatWeb.
"""

from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright

from src.automation.locators import (
    GOV_DIGITAL_LOCATORS,
    INCORPORAR_LOCATORS,
    RECEBER_LOCATORS
)

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


@pytest.fixture(scope="module")
def browser_page():
    """Instância de navegador isolada para testar parsing de seletores sobre HTML local."""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        yield page
        context.close()
        browser.close()


def test_gov_digital_login_selectors(browser_page):
    html_content = (FIXTURES_DIR / "gov_digital_login.html").read_text(encoding="utf-8")
    browser_page.set_content(html_content)

    user_input = browser_page.locator(GOV_DIGITAL_LOCATORS["login_username_input"])
    pw_input = browser_page.locator(GOV_DIGITAL_LOCATORS["login_password_input"])
    submit_btn = browser_page.locator(GOV_DIGITAL_LOCATORS["login_submit_button"])
    sispat_link = browser_page.locator(GOV_DIGITAL_LOCATORS["sispat_link"])

    assert user_input.is_visible()
    assert pw_input.is_visible()
    assert submit_btn.is_visible()
    assert sispat_link.is_visible()


def test_incorporar_filter_and_table_selectors(browser_page):
    html_content = (FIXTURES_DIR / "sispat_incorporar_lista.html").read_text(encoding="utf-8")
    browser_page.set_content(html_content)

    origem_select = browser_page.locator(INCORPORAR_LOCATORS["org_origem_select"])
    ntermo_input = browser_page.locator(INCORPORAR_LOCATORS["n_termo_input"])
    desc_input = browser_page.locator(INCORPORAR_LOCATORS["descricao_input"])
    pesquisar_btn = browser_page.locator(INCORPORAR_LOCATORS["pesquisar_button"])
    table_elem = browser_page.locator(INCORPORAR_LOCATORS["table_results"])
    select_bem = browser_page.locator(INCORPORAR_LOCATORS["select_bem_link"])
    desc_text = browser_page.locator(INCORPORAR_LOCATORS["description_text"])

    assert origem_select.is_visible()
    assert ntermo_input.is_visible()
    assert desc_input.is_visible()
    assert pesquisar_btn.is_visible()
    assert table_elem.is_visible()
    assert select_bem.is_visible()
    assert "COMPUTADOR" in desc_text.text_content()


def test_incorporar_cad_modal_selectors(browser_page):
    html_content = (FIXTURES_DIR / "sispat_incorporar_cad.html").read_text(encoding="utf-8")
    browser_page.set_content(html_content)

    rp_input = browser_page.locator(INCORPORAR_LOCATORS["rp_input"])
    search_unidade_btn = browser_page.locator(INCORPORAR_LOCATORS["search_unidade_button"])
    confirm_btn = browser_page.locator(INCORPORAR_LOCATORS["confirm_button"])
    destino_input = browser_page.locator(INCORPORAR_LOCATORS["destino_search_input"])
    destino_search_btn = browser_page.locator(INCORPORAR_LOCATORS["destino_search_button"])
    select_destino = browser_page.locator(INCORPORAR_LOCATORS["select_destino_link"])
    imprimir_depois = browser_page.locator(INCORPORAR_LOCATORS["imprimir_depois_button"])

    assert rp_input.is_visible()
    assert search_unidade_btn.is_visible()
    assert confirm_btn.is_visible()
    assert destino_input.is_visible()
    assert destino_search_btn.is_visible()
    assert select_destino.is_visible()
    assert imprimir_depois.is_visible()


def test_receber_selectors(browser_page):
    html_content = (FIXTURES_DIR / "sispat_receber_lista.html").read_text(encoding="utf-8")
    browser_page.set_content(html_content)

    header = browser_page.locator(RECEBER_LOCATORS["header_verification"])
    pesquisar = browser_page.locator(RECEBER_LOCATORS["pesquisar_button"])
    link = browser_page.locator(RECEBER_LOCATORS["receive_transfer_link"])
    date_in = browser_page.locator(RECEBER_LOCATORS["date_input"])
    cal_btn = browser_page.locator(RECEBER_LOCATORS["calendar_button"])
    today_btn = browser_page.locator(RECEBER_LOCATORS["today_button"]).first
    confirm_btn = browser_page.locator(RECEBER_LOCATORS["confirm_receive_button"])
    msg = browser_page.locator(RECEBER_LOCATORS["success_message"]).first

    assert header.is_visible()
    assert pesquisar.is_visible()
    assert link.is_visible()
    assert date_in.is_visible()
    assert cal_btn.is_visible()
    assert today_btn.is_visible()
    assert confirm_btn.is_visible()
    assert "recebido com sucesso" in msg.text_content()
