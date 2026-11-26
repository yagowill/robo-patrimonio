"""
Centralização de seletores e locators para automação do Governo Digital e SispatWeb.
Isolados da lógica de execução para facilitar manutenção caso a interface do órgão mude.
"""

# Formulário de filtro de bens para incorporar
FORM_INCORPORAR_PREFIX = "incorporar_bem_destinado_ao_orgao_form_pesq"
FORM_CAD_PREFIX = "incorporar_bem_destinado_ao_orgao_form_cad"
FORM_LISTA_PREFIX = "incorporar_bem_destinado_ao_orgao_form_lista"
MODAL_UNIDADE_PREFIX = "modal_searchUnidadeDestino_unidade_search_form"
FORM_RECEBER_PREFIX = "entidade_form_cad2"

GOV_DIGITAL_LOCATORS = {
    "login_username_input": 'input[id="form_login:login_username"]',
    "login_password_input": 'input[id="form_login:login_password"]',
    "login_submit_button": 'a[id="form_login:button_login"]',
    "sispat_link": 'a[href="/sispat"][title="SispatWeb"]',
    "logged_in_verification": 'text="Entrada por Transferência Não Incorporado"',
}

INCORPORAR_LOCATORS = {
    # Filtro
    "menu_link": 'text="Entrada por Transferência Não Incorporado"',
    "org_origem_select": f'select[name="{FORM_INCORPORAR_PREFIX}:j_id425"]',
    "n_termo_input": f'input[name="{FORM_INCORPORAR_PREFIX}:descricaobem"]',
    "descricao_input": f'input[name="{FORM_INCORPORAR_PREFIX}:descricaomaterial"]',
    "pesquisar_button": f'input[name="{FORM_INCORPORAR_PREFIX}:j_id438"][value="Pesquisar"]',

    # Tabela e seleção do bem
    "table_results": f'table[id*="{FORM_LISTA_PREFIX}:patrimonios"]',
    "select_bem_link": f'a[id*="{FORM_LISTA_PREFIX}:patrimonios:0:incorporarbens"]',
    "description_text": f'td[id*="{FORM_LISTA_PREFIX}:patrimonios:0:j_id446"]',

    # Cadastro / Confirmação de RP e Destino
    "rp_input": f'input[id*="{FORM_CAD_PREFIX}:rpInicial"]',
    "search_unidade_button": f'input[value="Pesquisar"][id*="{FORM_CAD_PREFIX}:selecionarunidadelocalizacaodestino"]',
    "destino_search_input": f'input[name="{MODAL_UNIDADE_PREFIX}:j_id770"]',
    "destino_search_button": f'input[value="Pesquisar"][id*="{MODAL_UNIDADE_PREFIX}:j_id778"]',
    "select_destino_link": f'a[id*="{MODAL_UNIDADE_PREFIX}:unidadesearchUnidadeDestino:0:confirmacaoorigem"]',
    "confirm_button": f'input[id*="{FORM_CAD_PREFIX}:Incorporar"]',
    "imprimir_depois_button": f'input[id*="{FORM_LISTA_PREFIX}:cancelaimpressao"]',
    "error_message_span": 'div.erros > table > tbody > tr > td > span',
    "cancel_button": 'input[value="Cancelar"]'
}

RECEBER_LOCATORS = {
    "header_verification": 'text="Receber Termo de Empréstimo e Transferência Interna"',
    "pesquisar_button": 'input[type="submit"][value="Pesquisar"]',
    "receive_transfer_link": 'a[title*="Receber Termo de Movimentação"]',
    "date_input": f'input[id="{FORM_RECEBER_PREFIX}:dataRecebimentoInputDate"]',
    "calendar_button": f'img[id="{FORM_RECEBER_PREFIX}:dataRecebimentoPopupButton"]',
    "today_button": 'div.rich-calendar-tool-btn:has-text("Today"), div.rich-calendar-tool-btn:has-text("Hoje")',
    "confirm_receive_button": f'input[id="{FORM_RECEBER_PREFIX}:receber"][value="Receber"]',
    "success_message": 'span.rich-messages-label:has-text("recebido com sucesso.")'
}
