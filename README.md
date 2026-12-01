# 🤖 Robô Patrimônio SispatWeb (Arquitetura Web Desacoplada)

Aplicação web desacoplada para automação de tarefas repetitivas no **SispatWeb** (Governo do Estado do Pará) com login via **Governo Digital**. 

Substitui a antiga interface desktop acoplada com tela de logs por uma **arquitetura moderna orientada a eventos**, **painel web com progresso visual e estados por item em tempo real (SSE)**, **armazenamento seguro de credenciais por usuário (AES-GCM)** e **controle de concorrência com sessão única por conta do Governo Digital**.

---

## 🎯 Principais Características e Regras de Domínio

1. **Controle Estrito de Sessão Única por Conta:**
   - O Governo Digital permite apenas **1 sessão ativa por usuário**.
   - O sistema gerencia uma fila serializada por conta: se a mesma conta submeter múltiplos jobs, o segundo aguarda no status `Na fila (aguardando liberação da sessão do Governo Digital)`, enquanto contas diferentes rodam concorrentemente.
2. **Credenciais Criptografadas por Usuário:**
   - Credenciais do Governo Digital são armazenadas criptografadas em repouso com chave mestra externa (`MASTER_ENCRYPTION_KEY`), sem depender de um único `.env` global para múltiplos usuários.
3. **UX Orientada a Estados (Sem Tela de Logs Brutos na UI):**
   - **Status do Job:** `Na fila`, `Em processamento` (com barra de progresso visual `processados/total` e etapa atual), `Concluído`, `Concluído com falhas` e `Falhou`.
   - **Status por Item (RP / Termo):** Tabela interativa com badges de estado (`Pendente`, `Incorporado`, `Recebido`, `Falhou`) e mensagem amigável e objetiva quando falha (ex: *"RP não encontrado no filtro"*, *"Descrição divergente"*).
   - **Reprocessamento Seletivo:** Botão para reprocessar apenas os itens com falha do job anterior.
   - **Observabilidade Interna:** Evidências técnicas (captura de tela + snapshot HTML) salvas em disco no servidor apenas para diagnóstico de suporte.
4. **Planilhas com Múltiplas Descrições:**
   - Aceita `.xlsx` e `.csv` com colunas `RP`/`Patrimonio` e `Descrição` (além de colunas opcionais `Órgão`, `Nº Termo`, `Unidade`).
   - Os itens são **agrupados por descrição**: o filtro do SispatWeb é aplicado uma única vez por grupo (ex.: 5 RPs de "CADEIRA" => 1 filtro), sem perder a descrição individual de cada RP.
   - Cada item mantém sua própria descrição esperada e parâmetros por linha.
5. **Valores Padrão na Interface:**
   - Órgão de Origem começa selecionado em **FISP** e Unidade de Destino em **UNIDADE DE PATRIMONIO** (os mais usados no dia a dia).
6. **Modo Simulação (`dry_run`):**
   - Permite simular a automação completa parando antes da confirmação destrutiva final.
7. **Automação Desacoplada & Testes Sem Homologação:**
   - Suíte de 22 testes automatizados cobrindo regras unitárias, seletores Playwright via fixtures HTML locais e testes de integração de API/Fila com `MockAutomationClient`.

---

## 🏗️ Estrutura do Projeto

```
robo-patrimonio/
├── src/
│   ├── core/                  # Regras puras de domínio
│   │   ├── config.py          # Configurações globais e caminhos
│   │   ├── crypto.py          # Criptografia Fernet/AES de credenciais em repouso
│   │   ├── enums.py           # JobStatus, ItemStatus, TaskType
│   │   ├── errors.py          # Exceções e mapeamento de mensagens amigáveis
│   │   ├── rp_parser.py       # Parser de RPs (intervalos, vírgulas, quebras de linha)
│   │   └── spreadsheet_parser.py # Parser de .xlsx/.csv com descrição por item
│   ├── db/                    # Persistência e modelos SQLAlchemy
│   │   ├── models.py          # Tabelas: AppUser, AuthSession, InviteToken, UserCredential, AutomationJob, JobItem, JobEvidence, Orgao, UnidadeLocalizacao
│   │   └── session.py         # Configuração de sessões de banco
│   ├── automation/            # Camada Playwright isolada
│   │   ├── locators.py        # Centralização dos seletores CSS/XPath
│   │   ├── client.py          # AutomationClient (headless=True, dry_run, captura de evidências)
│   │   └── mock_client.py     # MockAutomationClient determinístico para testes
│   ├── orchestration/         # Fila e gerenciador de concorrência
│   │   ├── lock.py            # UserSessionLockManager (sessão única por conta)
│   │   ├── events.py          # JobEventBus (Pub/Sub para SSE)
│   │   ├── job_runner.py      # Ciclo de vida de execução do job e itens
│   │   └── queue.py           # Fila em background e pool de workers
│   └── api/                   # Camada Web FastAPI
│       ├── main.py            # FastAPI app, CORS, ciclo de vida e Dashboard SPA embutido
│       ├── auth.py            # Hash de senha, sessões HttpOnly, convites e dependencies
│       ├── schemas.py         # Schemas Pydantic DTOs
│       └── routes/            # Endpoints: /api/jobs, /api/credentials, /api/catalog, /api/events, /api/auth, /api/admin
├── tests/
│   ├── conftest.py            # Fixtures de banco em memória e TestClient FastAPI
│   ├── fixtures/              # Snapshots HTML simulados do SispatWeb
│   ├── unit/                  # Testes de parser de RPs, criptografia, erros e lock
│   ├── automation/            # Testes com fixtures HTML locais e seletores
│   └── integration/           # Testes de fluxo de API, fila e reprocessamento
├── pytest.ini                 # Configuração da suíte pytest
└── requirements.txt           # Dependências do projeto
```

---

## 🔐 Autenticação Web e Convites

- O usuário web é **independente** da conta do Governo Digital.
- O administrador inicial é criado na subida da aplicação a partir das variáveis de ambiente `ADMIN_USERNAME` e `ADMIN_PASSWORD`.
- Usuários comuns são criados somente pelo administrador, que gera um **Token no painel web**.
- Com o token, o usuário realiza o auto-cadastro na tela de acesso.
- A sessão web é mantida em cookie `HttpOnly`; a credencial do Governo Digital é cadastrada **depois** do login e fica vinculada apenas àquele usuário.
- Jobs, histórico, itens, evidências e eventos SSE são filtrados pelo usuário autenticado.

### Variáveis de ambiente

| Variável | Descrição | Padrão |
|---|---|---|
| `ADMIN_USERNAME` | Usuário web do administrador inicial | `admin` |
| `ADMIN_PASSWORD` | Senha web do administrador inicial (obrigatório para criar o admin) | vazio |
| `MASTER_ENCRYPTION_KEY` | Chave mestra para criptografar credenciais em repouso | chave de desenvolvimento |
| `SESSION_COOKIE_NAME` | Nome do cookie de sessão | `sispat_session` |
| `SESSION_TTL_HOURS` | Validade da sessão em horas | `8` |
| `SESSION_COOKIE_SECURE` | Envia o cookie apenas via HTTPS | `false` |
| `INVITE_TTL_HOURS` | Validade padrão do convite em horas | `72` |
| `CORS_ORIGINS` | Origens permitidas (separadas por vírgula) | `http://localhost:8000,http://127.0.0.1:8000` |

> Em produção, defina `ADMIN_PASSWORD`, `MASTER_ENCRYPTION_KEY` e `SESSION_COOKIE_SECURE=true` atrás de HTTPS.

### Endpoints de autenticação e administração

| Método | Rota | Finalidade |
|---|---|---|
| `POST` | `/api/auth/register` | Auto-cadastro com token de convite |
| `POST` | `/api/auth/login` | Login web e cookie de sessão |
| `POST` | `/api/auth/logout` | Encerra a sessão |
| `GET` | `/api/auth/me` | Usuário autenticado |
| `POST` | `/api/admin/invites` | Admin gera token de convite |
| `GET` | `/api/admin/invites` | Admin lista convites |
| `POST` | `/api/admin/invites/{id}/revoke` | Admin revoga convite |

---

## 🚀 Como Executar

### 1. Criar e ativar o ambiente virtual

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### 2. Iniciar o servidor da Aplicação Web

```bash
export ADMIN_USERNAME=admin
export ADMIN_PASSWORD="troque-esta-senha"
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
```

Acesse no navegador:
- **Painel Web (Login + Dashboard Interativo):** [http://localhost:8000](http://localhost:8000)
- **Documentação Interativa Swagger:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Verificação de Saúde:** [http://localhost:8000/health](http://localhost:8000/health)

Fluxo inicial: entre como administrador, gere um convite no painel, reparta o token e deixe cada usuário criar sua conta e cadastrar sua própria credencial do Governo Digital.

---

## 🧪 Como Executar a Suíte de Testes

Os testes rodam sem necessidade de acesso à internet nem ao SispatWeb de produção:

```bash
pytest -v
```

**Resultado atual:** suíte cobrindo parser de planilhas, agrupamento por descrição, autenticação, convites, isolamento entre usuários e filtro de eventos SSE com `MockAutomationClient`.

---

## 📡 Novos Endpoints para Planilhas

| Método | Rota | Finalidade |
|---|---|---|
| `POST` | `/api/jobs/parse-spreadsheet` | Envia o arquivo (`.xlsx`/`.csv`) e retorna o preview com total de itens, descrições detectadas e linhas inválidas. |
| `POST` | `/api/jobs/batch` | Cria o job com os itens retornados no preview, agrupando automaticamente as filtragens por descrição. |
