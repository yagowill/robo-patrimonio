"""
Cliente de automação Playwright desacoplado de qualquer interface gráfica.
Gerencia ciclo de vida do navegador, login, navegação, incorporação de bens,
recebimento de termos e captura interna de evidências (screenshot/html).
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional, Tuple, Dict, Any

from playwright.sync_api import sync_playwright, Page, Browser, BrowserContext, Playwright, TimeoutError

from src.core.config import (
    PLAYWRIGHT_HEADLESS,
    PLAYWRIGHT_DEFAULT_TIMEOUT_MS,
    GOV_DIGITAL_URL,
    SISPAT_URL,
    SISPAT_RECEBER_URL,
    SISPAT_INCORPORAR_URL,
    EVIDENCE_DIR
)
from src.core.errors import (
    LoginFailedError,
    ItemNotFoundError,
    DescriptionMismatchError,
    TimeoutAutomationError,
    AutomationBaseError
)
from src.automation.locators import (
    GOV_DIGITAL_LOCATORS,
    INCORPORAR_LOCATORS,
    RECEBER_LOCATORS
)


class AutomationClient:
    """
    Cliente de automação Playwright para SispatWeb.
    """

    def __init__(
        self,
        headless: bool = PLAYWRIGHT_HEADLESS,
        timeout_ms: int = PLAYWRIGHT_DEFAULT_TIMEOUT_MS,
        log_callback: Optional[Callable[[str], None]] = None,
        page: Optional[Page] = None
    ):
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.log_callback = log_callback or (lambda msg: None)

        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self.page: Optional[Page] = page

    def _log(self, message: str):
        """Emite log interno para observabilidade do backend."""
        self.log_callback(f"[AutomationClient] {message}")

    def start_browser(self) -> Page:
        """Inicia a instância do navegador Playwright."""
        if self.page:
            return self.page

        self._log(f"Iniciando navegador (headless={self.headless})...")
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(
            headless=self.headless,
            args=["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"]
        )
        self._context = self._browser.new_context(
            viewport={"width": 1280, "height": 800},
            ignore_https_errors=True
        )
        self.page = self._context.new_page()
        self.page.set_default_timeout(self.timeout_ms)
        self._log("Navegador pronto.")
        return self.page

    def stop_browser(self):
        """Encerra a sessão do navegador e limpa recursos."""
        self._log("Finalizando navegador...")
        try:
            if self.page and not self.page.is_closed():
                self.page.close()
        except Exception as e:
            self._log(f"Aviso ao fechar página: {e}")

        try:
            if self._context:
                self._context.close()
        except Exception as e:
            self._log(f"Aviso ao fechar contexto: {e}")

        try:
            if self._browser:
                self._browser.close()
        except Exception as e:
            self._log(f"Aviso ao fechar browser: {e}")

        try:
            if self._playwright:
                self._playwright.stop()
        except Exception as e:
            self._log(f"Aviso ao parar playwright: {e}")

        self.page = None
        self._context = None
        self._browser = None
        self._playwright = None
        self._log("Navegador finalizado.")

    def capture_evidence(self, job_id: int, item_identifier: Optional[str] = None, prefix: str = "evidence") -> Tuple[Optional[str], Optional[str]]:
        """
        Salva screenshot e snapshot HTML no diretório de evidências interno do backend.
        Retorna (screenshot_path, html_path).
        """
        if not self.page:
            return None, None

        try:
            job_evidence_dir = EVIDENCE_DIR / f"job_{job_id}"
            job_evidence_dir.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            ident = f"_{item_identifier}" if item_identifier else ""
            base_filename = f"{prefix}{ident}_{timestamp}"

            screenshot_path = job_evidence_dir / f"{base_filename}.png"
            html_path = job_evidence_dir / f"{base_filename}.html"

            self.page.screenshot(path=str(screenshot_path), full_page=True)
            html_content = self.page.content()
            html_path.write_text(html_content, encoding="utf-8")

            self._log(f"Evidência interna salva em: {screenshot_path}")
            return str(screenshot_path), str(html_path)
        except Exception as e:
            self._log(f"Falha ao salvar evidência interna: {e}")
            return None, None

    def login(self, username: str, password: str) -> bool:
        """
        Realiza login no Governo Digital e redireciona para o SispatWeb.
        """
        if not username or not password:
            raise LoginFailedError("Credenciais de usuário ou senha não fornecidas.")

        self.start_browser()
        self._log("Navegando para o Governo Digital...")
        self.page.goto(GOV_DIGITAL_URL, wait_until="domcontentloaded")

        try:
            self.page.fill(GOV_DIGITAL_LOCATORS["login_username_input"], username)
            self.page.fill(GOV_DIGITAL_LOCATORS["login_password_input"], password)
            self.page.click(GOV_DIGITAL_LOCATORS["login_submit_button"])

            # Aguarda o link do SispatWeb aparecer indicando autenticação com sucesso
            self.page.wait_for_selector(GOV_DIGITAL_LOCATORS["sispat_link"], timeout=self.timeout_ms)
            self._log("Autenticado no Governo Digital com sucesso.")
        except TimeoutError:
            self._log("Timeout na autenticação do Governo Digital.")
            raise LoginFailedError("Credenciais inválidas ou portal do Governo Digital indisponível.")

        # Navega para o SispatWeb
        self._log("Acessando SispatWeb...")
        self.page.goto(SISPAT_URL, wait_until="domcontentloaded")

        try:
            self.page.wait_for_selector(GOV_DIGITAL_LOCATORS["logged_in_verification"], timeout=self.timeout_ms)
            self._log("SispatWeb carregado com sucesso.")
            return True
        except TimeoutError:
            self._log("Timeout ao carregar tela inicial do SispatWeb.")
            raise LoginFailedError("Não foi possível acessar a página principal do SispatWeb após o login.")

    def navigate_to_incorporar(self):
        """Navega para a tela de 'Entrada por Transferência Não Incorporado'."""
        self._log("Navegando para 'Entrada por Transferência Não Incorporado'...")
        self.page.goto(SISPAT_INCORPORAR_URL, wait_until="domcontentloaded")
        self.page.wait_for_selector(INCORPORAR_LOCATORS["org_origem_select"], timeout=self.timeout_ms)

    def filter_incorporar(self, origem: str, ntermo: str, descricao: str):
        """Preenche o formulário de filtros e clica em Pesquisar."""
        self._log(f"Aplicando filtros: Origem='{origem}', Termo='{ntermo}', Descrição='{descricao}'")
        try:
            self.page.wait_for_selector(INCORPORAR_LOCATORS["org_origem_select"], timeout=self.timeout_ms)
            if origem:
                self.page.select_option(INCORPORAR_LOCATORS["org_origem_select"], label=origem)
            if ntermo:
                self.page.fill(INCORPORAR_LOCATORS["n_termo_input"], str(ntermo))
            if descricao:
                self.page.fill(INCORPORAR_LOCATORS["descricao_input"], str(descricao))

            self.page.click(INCORPORAR_LOCATORS["pesquisar_button"])
            self.page.wait_for_load_state("networkidle")
            self._log("Filtro executado.")
        except TimeoutError:
            raise TimeoutAutomationError("filtragem de bens a incorporar")

    def incorporate_item(
        self,
        rp: str,
        destino: str,
        descricao_esperada: str,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Executa a incorporação de um único RP.
        Retorna dicionário com status de sucesso ou erro.
        """
        self._log(f"Iniciando incorporação do RP {rp}...")

        # Aguarda tabela de resultados
        try:
            self.page.wait_for_selector(INCORPORAR_LOCATORS["table_results"], timeout=10000)
            select_link = self.page.locator(INCORPORAR_LOCATORS["select_bem_link"]).first
            desc_elem = self.page.locator(INCORPORAR_LOCATORS["description_text"]).first

            if not select_link.is_visible(timeout=5000):
                raise ItemNotFoundError(rp)

            descricao_sistema = desc_elem.text_content().strip() if desc_elem.is_visible() else ""

            # Validação da descrição informada
            if descricao_esperada and descricao_esperada.strip().lower() not in descricao_sistema.lower():
                raise DescriptionMismatchError(expected=descricao_esperada, actual=descricao_sistema)

            select_link.click()
            self.page.wait_for_selector(INCORPORAR_LOCATORS["rp_input"], timeout=self.timeout_ms)

            # Preenchimento do RP
            self.page.fill(INCORPORAR_LOCATORS["rp_input"], str(rp))

            # Busca e seleção de Unidade de Destino
            self.page.click(INCORPORAR_LOCATORS["search_unidade_button"])
            self.page.wait_for_selector(INCORPORAR_LOCATORS["destino_search_input"], timeout=self.timeout_ms)
            self.page.fill(INCORPORAR_LOCATORS["destino_search_input"], destino)
            self.page.click(INCORPORAR_LOCATORS["destino_search_button"])
            self.page.wait_for_load_state("networkidle")

            self.page.click(INCORPORAR_LOCATORS["select_destino_link"])
            self.page.wait_for_load_state("networkidle")

            self.page.wait_for_selector(INCORPORAR_LOCATORS["confirm_button"], timeout=self.timeout_ms)

            # Suporte ao modo dry-run (para antes de submeter a incorporação destrutiva)
            if dry_run:
                self._log(f"[DRY-RUN] Simulação concluída para RP {rp}. Cancelando...")
                self.page.click(INCORPORAR_LOCATORS["cancel_button"])
                self.page.wait_for_load_state("networkidle")
                return {
                    "success": True,
                    "rp": rp,
                    "description": descricao_sistema,
                    "dry_run": True,
                    "message": "Simulado com sucesso (dry-run)."
                }

            # Confirmação efetiva
            self.page.click(INCORPORAR_LOCATORS["confirm_button"])
            self.page.wait_for_load_state("networkidle")

            # Verifica se deu sucesso (botão 'Imprimir Depois' surge)
            try:
                self.page.wait_for_selector(INCORPORAR_LOCATORS["imprimir_depois_button"], timeout=10000)
                self.page.click(INCORPORAR_LOCATORS["imprimir_depois_button"])
                self.page.wait_for_load_state("networkidle")
                return {
                    "success": True,
                    "rp": rp,
                    "description": descricao_sistema,
                    "message": "Incorporado com sucesso."
                }
            except TimeoutError:
                # Caso ocorra mensagem de erro na tela
                err_span = self.page.locator(INCORPORAR_LOCATORS["error_message_span"])
                msg = err_span.text_content().strip() if err_span.is_visible() else "Erro desconhecido na confirmação."
                # Tenta cancelar para voltar à lista limpa
                try:
                    self.page.click(INCORPORAR_LOCATORS["cancel_button"])
                    self.page.wait_for_load_state("networkidle")
                except Exception:
                    pass
                return {
                    "success": False,
                    "rp": rp,
                    "error": msg
                }

        except ItemNotFoundError:
            raise
        except DescriptionMismatchError:
            raise
        except TimeoutError:
            raise TimeoutAutomationError(f"incorporação do RP {rp}")

    def navigate_to_receber(self):
        """Navega para a tela de 'Distribuídos Não Recebidos'."""
        self._log("Navegando para 'Distribuídos Não Recebidos'...")
        self.page.goto(SISPAT_RECEBER_URL, wait_until="domcontentloaded")
        self.page.wait_for_selector(RECEBER_LOCATORS["header_verification"], timeout=self.timeout_ms)
        self.page.click(RECEBER_LOCATORS["pesquisar_button"])
        self.page.wait_for_load_state("networkidle")

    def receive_next_transfer(self, dry_run: bool = False) -> Dict[str, Any]:
        """
        Recebe o próximo termo disponível na lista.
        Retorna dicionário informando se encontrou item, se recebeu ou se a lista terminou.
        """
        try:
            # Verifica se há link disponível
            link = self.page.locator(RECEBER_LOCATORS["receive_transfer_link"]).first
            if not link.is_visible(timeout=5000):
                return {"has_more": False, "message": "Nenhum termo restante."}

            link.click()
            self.page.wait_for_selector(RECEBER_LOCATORS["date_input"], state="visible", timeout=self.timeout_ms)

            # Clica no calendário e em 'Hoje'
            self.page.click(RECEBER_LOCATORS["calendar_button"])
            self.page.wait_for_selector(RECEBER_LOCATORS["today_button"], state="visible", timeout=5000)
            self.page.click(RECEBER_LOCATORS["today_button"])
            self.page.wait_for_timeout(300)

            if dry_run:
                self._log("[DRY-RUN] Simulação de recebimento concluída.")
                return {"has_more": True, "success": True, "dry_run": True, "message": "Recebimento simulado (dry-run)."}

            self.page.click(RECEBER_LOCATORS["confirm_receive_button"])
            self.page.wait_for_load_state("networkidle")

            self.page.wait_for_selector(RECEBER_LOCATORS["success_message"], state="visible", timeout=10000)
            confirm_text = self.page.locator(RECEBER_LOCATORS["success_message"]).first.text_content().strip()

            return {
                "has_more": True,
                "success": True,
                "message": confirm_text
            }
        except TimeoutError:
            return {"has_more": False, "message": "Nenhum termo pendente localizado."}
