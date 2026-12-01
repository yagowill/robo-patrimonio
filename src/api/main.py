"""
Aplicação Principal FastAPI para o Robô Patrimônio SispatWeb.
Disponibiliza rotas REST, canal SSE para tempo real e interface web completa (SPA).
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from src.core.config import CORS_ORIGINS
from src.db.session import init_db
from src.orchestration.queue import job_queue
from src.api.auth import bootstrap_admin
from src.api.routes import jobs, credentials, catalog, events, auth, admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ciclo de vida da aplicação: inicializa banco e fila na subida e para na descida."""
    # Inicializa banco de dados e cria o admin inicial
    init_db()
    bootstrap_admin()
    # Inicia a fila de execução em background
    job_queue.start()
    yield
    # Finaliza a fila no encerramento
    job_queue.stop(wait=False)


app = FastAPI(
    title="Robô Patrimônio SispatWeb - API",
    description="Automação Web Desacoplada para Incorporação e Recebimento no SispatWeb.",
    version="2.0.0",
    lifespan=lifespan
)

# Configuração de CORS para permitir acessos locais e de rede interna
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registro dos roteadores
app.include_router(jobs.router)
app.include_router(credentials.router)
app.include_router(catalog.router)
app.include_router(events.router)
app.include_router(auth.router)
app.include_router(admin.router)


@app.get("/health", tags=["Health"])
def health_check():
    """Endpoint de verificação de integridade da API e dos serviços em background."""
    return {
        "status": "healthy",
        "version": "2.0.0",
        "queue_started": job_queue._started,
        "max_workers": job_queue.max_workers
    }


@app.get("/", response_class=HTMLResponse, tags=["UI"])
def serve_web_ui():
    """
    Interface Web Moderna orientada a estados visuais e progresso em tempo real,
    substituindo a antiga tela de logs brutos por uma UX limpa e intuitiva.
    """
    html_content = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Robô Patrimônio SispatWeb</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <style>
    .badge-queued { background-color: #fef3c7; color: #92400e; border: 1px solid #fde68a; }
    .badge-processing { background-color: #dbeafe; color: #1e40af; border: 1px solid #bfdbfe; }
    .badge-completed { background-color: #d1fae5; color: #065f46; border: 1px solid #a7f3d0; }
    .badge-completed_with_errors { background-color: #ffedd5; color: #9a3412; border: 1px solid #fed7aa; }
    .badge-failed { background-color: #fee2e2; color: #991b1b; border: 1px solid #fecaca; }
    .badge-pending { background-color: #f3f4f6; color: #4b5563; }
    .badge-incorporated { background-color: #d1fae5; color: #065f46; }
    .badge-received { background-color: #e0e7ff; color: #3730a3; }
  </style>
</head>
<body class="bg-slate-50 text-slate-800 min-h-screen">
  <!-- Topbar -->
  <header class="bg-indigo-700 text-white shadow-md">
    <div class="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
      <div class="flex items-center space-x-3">
        <i class="fa-solid fa-robot text-2xl text-indigo-200"></i>
        <div>
          <h1 class="text-xl font-bold tracking-tight">Robô Patrimônio SispatWeb</h1>
          <p class="text-xs text-indigo-200">Painel de Automação & Controle de Sessões</p>
        </div>
      </div>
      <div class="flex items-center space-x-3 text-sm">
        <span id="sse-indicator" class="flex items-center space-x-2 text-xs bg-indigo-800 px-3 py-1 rounded-full text-indigo-200">
          <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
          <span>Tempo Real Ativo</span>
        </span>
        <span id="user-indicator" class="hidden items-center space-x-2 text-xs bg-indigo-800 px-3 py-1 rounded-full text-indigo-200">
          <i class="fa-solid fa-user"></i>
          <span id="user-name"></span>
        </span>
      </div>
    </div>
  </header>

  <!-- Painel de Autenticação -->
  <div id="auth-panel" class="max-w-md mx-auto mt-10 hidden">
    <div class="bg-white rounded-xl shadow-sm border border-slate-200 p-6 space-y-4">
      <div class="flex items-center space-x-2 text-indigo-700">
        <i class="fa-solid fa-shield-halved text-xl"></i>
        <h2 id="auth-title" class="text-lg font-bold">Acessar Painel</h2>
      </div>
      <p id="auth-hint" class="text-xs text-slate-500">Use seu usuário web. A credencial do Governo Digital pode ser cadastrada depois.</p>

      <div id="auth-login-form" class="space-y-3">
        <input type="text" id="auth-username" placeholder="Usuário web" class="w-full text-sm px-3 py-2 border rounded-lg outline-none">
        <input type="password" id="auth-password" placeholder="Senha web" class="w-full text-sm px-3 py-2 border rounded-lg outline-none">
        <button id="btn-login" class="w-full bg-indigo-700 hover:bg-indigo-800 text-white text-sm font-semibold py-2.5 rounded-lg">
          Entrar
        </button>
        <button id="btn-show-register" class="w-full text-xs text-indigo-600 hover:text-indigo-800 font-medium">
          Tenho um convite / Cadastrar usuário
        </button>
      </div>

      <div id="auth-register-form" class="space-y-3 hidden">
        <input type="text" id="auth-invite-token" placeholder="Token do convite" class="w-full text-sm px-3 py-2 border rounded-lg outline-none">
        <input type="text" id="reg-username" placeholder="Usuário web" class="w-full text-sm px-3 py-2 border rounded-lg outline-none">
        <input type="text" id="reg-name" placeholder="Nome (opcional)" class="w-full text-sm px-3 py-2 border rounded-lg outline-none">
        <input type="password" id="reg-password" placeholder="Senha web" class="w-full text-sm px-3 py-2 border rounded-lg outline-none">
        <button id="btn-register" class="w-full bg-emerald-700 hover:bg-emerald-800 text-white text-sm font-semibold py-2.5 rounded-lg">
          Cadastrar com convite
        </button>
        <button id="btn-show-login" class="w-full text-xs text-indigo-600 hover:text-indigo-800 font-medium">
          Já tenho usuário / Voltar ao login
        </button>
      </div>

      <div id="auth-error" class="hidden text-xs text-rose-600 bg-rose-50 border border-rose-200 p-3 rounded-lg"></div>
    </div>
  </div>

  <main id="dashboard" class="max-w-7xl mx-auto px-4 py-6 grid grid-cols-1 lg:grid-cols-12 gap-6 hidden">
    <!-- Coluna Esquerda: Formulários de Ação e Credenciais (4 cols) -->
    <div class="lg:col-span-5 space-y-6">

      <!-- Card: Administração (visível somente para o administrador) -->
      <div id="admin-invite-area" class="hidden bg-white rounded-xl shadow-sm border border-indigo-200 p-5 space-y-3">
        <h2 class="text-base font-semibold text-slate-800 flex items-center space-x-2">
          <i class="fa-solid fa-user-shield text-indigo-600"></i>
          <span>Administração - Convites</span>
        </h2>
        <p class="text-xs text-slate-500">Gere um token e compartilhe com a pessoa que deve criar o usuário web.</p>
        <button id="btn-create-invite" class="w-full bg-slate-800 hover:bg-slate-900 text-white text-xs font-semibold py-2 rounded-lg">
          <i class="fa-solid fa-plus mr-1"></i>Gerar novo convite
        </button>
        <div id="invite-result" class="hidden text-xs bg-emerald-50 border border-emerald-200 text-emerald-800 p-3 rounded-lg">
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0 break-all">
              <b>Token do convite (copie agora):</b><br>
              <span id="invite-token" class="font-mono"></span>
            </div>
            <button id="btn-copy-invite" type="button" class="shrink-0 bg-emerald-700 hover:bg-emerald-800 text-white text-[11px] font-semibold py-1.5 px-2.5 rounded shadow-sm transition">
              <i class="fa-regular fa-copy mr-1"></i>Copiar
            </button>
          </div>
        </div>
      </div>

      <!-- Aviso quando não houver credencial cadastrada -->
      <div id="credential-warning" class="hidden bg-amber-50 border border-amber-200 text-amber-800 text-xs px-4 py-3 rounded-lg">
        <i class="fa-solid fa-circle-info mr-1"></i>
        Para iniciar as tarefas, cadastre sua credencial do Governo Digital no formulário abaixo.
      </div>

      <!-- Card: Credencial GovDigital -->
      <div class="bg-white rounded-xl shadow-sm border border-slate-200 p-5">
        <h2 class="text-base font-semibold text-slate-800 flex items-center justify-between">
          <span class="flex items-center space-x-2">
            <i class="fa-solid fa-key text-indigo-600"></i>
            <span>Credencial do Governo Digital</span>
          </span>
          <span class="text-xs font-normal text-slate-400">Armazenamento Criptografado</span>
        </h2>
        <form id="form-credential" class="mt-4 space-y-3">
          <div>
            <label class="block text-xs font-medium text-slate-600">Usuário do Governo Digital</label>
            <input type="text" id="cred-username" placeholder="ex: 00000000000 ou usuario.gov" required
                   class="mt-1 w-full text-sm px-3 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none">
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-600">Senha</label>
            <input type="password" id="cred-password" placeholder="••••••••" required
                   class="mt-1 w-full text-sm px-3 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 outline-none">
          </div>
          <button type="submit" class="w-full bg-slate-800 hover:bg-slate-900 text-white text-xs font-semibold py-2 px-4 rounded-lg transition">
            Salvar / Atualizar Credencial
          </button>
        </form>
      </div>

      <!-- Card: Nova Tarefa de Incorporação -->
      <div class="bg-white rounded-xl shadow-sm border border-slate-200 p-5">
        <div class="flex border-b border-slate-200 mb-4 pb-2 justify-between items-center">
          <h2 class="text-base font-semibold text-slate-800 flex items-center space-x-2">
            <i class="fa-solid fa-boxes-stacked text-indigo-600"></i>
            <span>Nova Incorporação</span>
          </h2>
          <label class="flex items-center space-x-2 text-xs text-amber-700 bg-amber-50 px-2 py-1 rounded border border-amber-200 cursor-pointer">
            <input type="checkbox" id="dry-run-toggle" class="rounded text-amber-600">
            <span>Modo Simulação (Dry-Run)</span>
          </label>
        </div>

        <form id="form-incorporate" class="space-y-3">
          <div>
            <label class="block text-xs font-medium text-slate-600">Conta GovDigital para Execução</label>
            <select id="inc-user-select" required class="mt-1 w-full text-sm px-3 py-2 border rounded-lg outline-none bg-white">
              <option value="">Selecione uma conta cadastrada...</option>
            </select>
          </div>

          <div>
            <label class="block text-xs font-medium text-slate-600">Órgão de Origem</label>
            <select id="inc-origem-select" required class="mt-1 w-full text-sm px-3 py-2 border rounded-lg outline-none bg-white">
              <option value="">Carregando órgãos...</option>
            </select>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-medium text-slate-600">Nº do Termo</label>
              <input type="text" id="inc-ntermo" placeholder="ex: 123/2026" required
                     class="mt-1 w-full text-sm px-3 py-2 border rounded-lg outline-none">
            </div>
            <div>
              <label class="block text-xs font-medium text-slate-600">Descrição do Bem</label>
              <input type="text" id="inc-descricao" placeholder="ex: COMPUTADOR" required
                     class="mt-1 w-full text-sm px-3 py-2 border rounded-lg outline-none">
            </div>
          </div>

          <div>
            <label class="block text-xs font-medium text-slate-600">Unidade de Destino</label>
            <select id="inc-destino-select" required class="mt-1 w-full text-sm px-3 py-2 border rounded-lg outline-none bg-white">
              <option value="">Carregando unidades...</option>
            </select>
          </div>

          <div>
            <div class="flex justify-between items-center">
              <label class="block text-xs font-medium text-slate-600">Lista de RPs (Patrimônios)</label>
              <span id="rp-count-badge" class="text-xs text-slate-400">0 RPs identificados</span>
            </div>
            <textarea id="inc-rps-input" rows="4" placeholder="Ex: 1000:1010 ou 1024, 1025 ou quebra de linha" required
                      class="mt-1 w-full text-sm px-3 py-2 border rounded-lg outline-none font-mono"></textarea>
            <p class="text-[11px] text-slate-400 mt-1">Suporta intervalos (inicio:fim), vírgulas ou quebras de linha.</p>
          </div>

          <button type="submit" class="w-full bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold py-2.5 px-4 rounded-lg shadow-sm transition flex items-center justify-center space-x-2">
            <i class="fa-solid fa-play"></i>
            <span>Iniciar Incorporação</span>
          </button>
        </form>
      </div>

      <!-- Card: Importação de Planilha com Múltiplas Descrições -->
      <div class="bg-white rounded-xl shadow-sm border border-slate-200 p-5">
        <h2 class="text-base font-semibold text-slate-800 flex items-center space-x-2 mb-3">
          <i class="fa-solid fa-file-excel text-emerald-600"></i>
          <span>Importar Planilha (RP + Descrição)</span>
        </h2>

        <p class="text-xs text-slate-500 mb-3">
          Ideal quando a lista possui <b>várias descrições diferentes</b>. O robô agrupa por descrição e filtra uma única vez por grupo.
        </p>

        <form id="form-spreadsheet" class="space-y-3">
          <div>
            <label class="block text-xs font-medium text-slate-600">Arquivo (.xlsx ou .csv)</label>
            <input type="file" id="sheet-file" accept=".xlsx,.xlsm,.csv" required
                   class="mt-1 w-full text-xs text-slate-600 file:mr-2 file:py-1.5 file:px-3 file:rounded file:border-0 file:bg-indigo-50 file:text-indigo-700 file:font-semibold">
          </div>

          <div>
            <label class="block text-xs font-medium text-slate-600">Conta GovDigital para Execução</label>
            <select id="sheet-user-select" required class="mt-1 w-full text-sm px-3 py-2 border rounded-lg outline-none bg-white">
              <option value="">Selecione a conta...</option>
            </select>
          </div>

          <div class="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3 text-xs text-slate-500" id="sheet-preview-empty">
            Faça o upload de uma planilha para visualizar o prévia dos itens.
          </div>

          <div id="sheet-preview-container" class="hidden">
            <div class="flex items-center justify-between mb-2">
              <span id="sheet-summary" class="text-xs font-semibold text-slate-700"></span>
              <span id="sheet-invalid-warning" class="text-xs text-rose-600"></span>
            </div>
            <div class="max-h-40 overflow-y-auto border border-slate-200 rounded-lg">
              <table class="w-full text-left text-xs">
                <thead class="bg-slate-50 text-slate-600 border-b border-slate-200 sticky top-0">
                  <tr>
                    <th class="py-1.5 px-2 font-semibold">RP</th>
                    <th class="py-1.5 px-2 font-semibold">Descrição</th>
                  </tr>
                </thead>
                <tbody id="sheet-preview-body" class="divide-y divide-slate-100"></tbody>
              </table>
            </div>
          </div>

          <button type="submit" id="sheet-start-btn" disabled class="w-full bg-emerald-700 hover:bg-emerald-800 disabled:bg-slate-400 text-white text-sm font-semibold py-2 px-4 rounded-lg shadow-sm transition flex items-center justify-center space-x-2">
            <i class="fa-solid fa-play"></i>
            <span>Iniciar Incorporação da Planilha</span>
          </button>
        </form>
      </div>

      <!-- Card: Tarefa de Recebimento de Termos -->
      <div class="bg-white rounded-xl shadow-sm border border-slate-200 p-5">
        <h2 class="text-base font-semibold text-slate-800 flex items-center space-x-2 mb-3">
          <i class="fa-solid fa-inbox text-indigo-600"></i>
          <span>Receber Distribuídos Não Recebidos</span>
        </h2>
        <form id="form-receive" class="space-y-3">
          <div>
            <label class="block text-xs font-medium text-slate-600">Conta GovDigital</label>
            <select id="rec-user-select" required class="mt-1 w-full text-sm px-3 py-2 border rounded-lg outline-none bg-white">
              <option value="">Selecione a conta...</option>
            </select>
          </div>
          <button type="submit" class="w-full bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold py-2 px-4 rounded-lg shadow-sm transition flex items-center justify-center space-x-2">
            <i class="fa-solid fa-check-double"></i>
            <span>Receber Todos os Termos Pendentes</span>
          </button>
        </form>
      </div>

    </div>

    <!-- Coluna Direita: Dashboard de Progresso, Detalhe do Job e Itens (7 cols) -->
    <div class="lg:col-span-7 space-y-6">
      
      <!-- Card: Status e Progresso Visual do Job Selecionado -->
      <div id="job-detail-card" class="bg-white rounded-xl shadow-sm border border-slate-200 p-5 hidden">
        <div class="flex items-center justify-between pb-3 border-b border-slate-100">
          <div>
            <div class="flex items-center space-x-2">
              <span id="job-task-badge" class="text-xs uppercase font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700">INCORPORAR</span>
              <span id="job-id-title" class="font-bold text-slate-800 text-lg">Job #1</span>
              <span id="job-status-badge" class="text-xs font-semibold px-2.5 py-0.5 rounded-full badge-processing">Em processamento</span>
              <span id="job-dryrun-badge" class="hidden text-xs bg-amber-100 text-amber-800 px-2 py-0.5 rounded">Simulação</span>
            </div>
            <p id="job-user-subtitle" class="text-xs text-slate-500 mt-0.5">Executado por: <b>-</b></p>
          </div>
          <div id="job-actions-container">
            <button id="btn-reprocess-failed" class="hidden bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold px-3 py-1.5 rounded-lg transition flex items-center space-x-1.5 shadow-sm">
              <i class="fa-solid fa-arrows-rotate"></i>
              <span>Reprocessar Falhas</span>
            </button>
          </div>
        </div>

        <!-- Etapa Atual e Barra de Progresso -->
        <div class="mt-4 space-y-2">
          <div class="flex justify-between items-center text-xs font-medium">
            <span id="job-current-step" class="text-slate-700 flex items-center space-x-1.5">
              <i class="fa-solid fa-circle-notch animate-spin text-indigo-600 mr-1"></i>
              <span>Aguardando início...</span>
            </span>
            <span id="job-progress-counter" class="text-slate-500 font-mono">0 / 0 (0%)</span>
          </div>

          <div class="w-full bg-slate-100 rounded-full h-3 overflow-hidden">
            <div id="job-progress-bar" class="bg-indigo-600 h-3 rounded-full transition-all duration-300" style="width: 0%"></div>
          </div>

          <!-- Resumo de Sucesso x Falhas -->
          <div class="flex items-center space-x-4 pt-1 text-xs">
            <span class="text-emerald-700 flex items-center space-x-1">
              <i class="fa-solid fa-check"></i>
              <span>Sucessos: <b id="stat-success">0</b></span>
            </span>
            <span class="text-rose-700 flex items-center space-x-1">
              <i class="fa-solid fa-xmark"></i>
              <span>Falhas: <b id="stat-failed">0</b></span>
            </span>
            <span class="text-slate-500 flex items-center space-x-1">
              <i class="fa-solid fa-list-check"></i>
              <span>Total: <b id="stat-total">0</b></span>
            </span>
          </div>
        </div>

        <!-- Tabela de Itens (RPs / Termos) -->
        <div class="mt-5">
          <div class="flex items-center justify-between mb-2">
            <h3 class="text-xs font-semibold text-slate-700 uppercase tracking-wider">Itens Processados</h3>
            <!-- Filtro de Itens -->
            <div class="flex space-x-1 text-xs">
              <button class="filter-item-btn px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-medium" data-filter="all">Todos</button>
              <button class="filter-item-btn px-2 py-0.5 rounded text-slate-500 hover:bg-slate-100" data-filter="failed">Com Falha</button>
              <button class="filter-item-btn px-2 py-0.5 rounded text-slate-500 hover:bg-slate-100" data-filter="success">Concluídos</button>
            </div>
          </div>

          <div class="max-h-72 overflow-y-auto border border-slate-200 rounded-lg">
            <table class="w-full text-left text-xs">
              <thead class="bg-slate-50 text-slate-600 border-b border-slate-200 sticky top-0">
                <tr>
                  <th class="py-2 px-3 font-semibold">Identificador (RP)</th>
                  <th class="py-2 px-3 font-semibold">Descrição Esperada</th>
                  <th class="py-2 px-3 font-semibold">Status</th>
                  <th class="py-2 px-3 font-semibold">Mensagem / Diagnóstico</th>
                </tr>
              </thead>
              <tbody id="items-table-body" class="divide-y divide-slate-100">
                <tr>
                  <td colspan="4" class="py-4 text-center text-slate-400">Nenhum item carregado.</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- Card: Histórico de Jobs Recentes -->
      <div class="bg-white rounded-xl shadow-sm border border-slate-200 p-5">
        <h2 class="text-base font-semibold text-slate-800 mb-3 flex items-center justify-between">
          <span class="flex items-center space-x-2">
            <i class="fa-solid fa-clock-rotate-left text-indigo-600"></i>
            <span>Histórico de Tarefas</span>
          </span>
          <button id="btn-refresh-history" class="text-xs text-indigo-600 hover:text-indigo-800 font-medium">
            <i class="fa-solid fa-rotate-right mr-1"></i>Atualizar
          </button>
        </h2>

        <div class="max-h-96 overflow-y-auto border border-slate-200 rounded-lg">
          <table class="w-full text-left text-xs">
            <thead class="bg-slate-50 text-slate-600 border-b border-slate-200 sticky top-0">
              <tr>
                <th class="py-2.5 px-3 font-semibold">ID</th>
                <th class="py-2.5 px-3 font-semibold">Tarefa</th>
                <th class="py-2.5 px-3 font-semibold">Conta</th>
                <th class="py-2.5 px-3 font-semibold">Status</th>
                <th class="py-2.5 px-3 font-semibold">Progresso</th>
                <th class="py-2.5 px-3 font-semibold text-right">Ação</th>
              </tr>
            </thead>
            <tbody id="jobs-table-body" class="divide-y divide-slate-100">
              <tr>
                <td colspan="6" class="py-4 text-center text-slate-400">Carregando histórico...</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

    </div>
  </main>

  <!-- Script do Frontend -->
  <script>
    let activeJobId = null;
    let cachedItems = [];
    let cachedSpreadsheetItems = [];
    let currentItemFilter = 'all';
    let currentUser = null;
    let lastInviteToken = '';

    // Status Map para Badges Amigáveis
    const statusLabels = {
      queued: { label: 'Na fila', class: 'badge-queued' },
      processing: { label: 'Em processamento', class: 'badge-processing' },
      completed: { label: 'Concluído', class: 'badge-completed' },
      completed_with_errors: { label: 'Concluído com falhas', class: 'badge-completed_with_errors' },
      failed: { label: 'Falhou', class: 'badge-failed' },
      pending: { label: 'Pendente', class: 'badge-pending' },
      incorporated: { label: 'Incorporado', class: 'badge-incorporated' },
      received: { label: 'Recebido', class: 'badge-received' }
    };

    // Inicialização: exige sessão web antes de carregar o painel
    document.addEventListener('DOMContentLoaded', async () => {
      setupLogoutButton();
      setupAuthListeners();
      const authenticated = await refreshCurrentUser();
      if (authenticated) {
        enterDashboard();
      } else {
        showAuthPanel();
      }
    });

    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && currentUser) {
        refreshCurrentUser().then(ok => {
          if (!ok) showAuthPanel('Sua sessão expirou. Entre novamente.');
        });
      }
    });

    // Botão de logout disponível sempre que houver usuário autenticado
    function setupLogoutButton() {
      const topbar = document.querySelector('header .max-w-7xl');
      if (!topbar || document.getElementById('btn-logout')) return;
      const btn = document.createElement('button');
      btn.id = 'btn-logout';
      btn.className = 'hidden text-xs bg-indigo-800 hover:bg-indigo-900 px-3 py-1 rounded-lg';
      btn.innerHTML = '<i class="fa-solid fa-right-from-bracket mr-1"></i>Sair';
      btn.addEventListener('click', async () => {
        await fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' });
        if (window.activeEventSource) window.activeEventSource.close();
        currentUser = null;
        btn.classList.add('hidden');
        showAuthPanel();
      });
      topbar.appendChild(btn);
    }

    // Converte erros da API (inclusive erros de validação 422) em mensagem legível
    function formatApiError(payload, fallback = 'Erro ao processar a solicitação.') {
      const detail = payload && payload.detail;
      if (typeof detail === 'string' && detail) return detail;

      if (Array.isArray(detail)) {
        const fieldNames = {
          token: 'Token do convite',
          username: 'Usuário web',
          password: 'Senha web',
          name: 'Nome',
          gov_username: 'Usuário do Governo Digital',
          origem: 'Órgão de origem',
          ntermo: 'Nº do termo',
          descricao: 'Descrição',
          destino: 'Unidade de destino',
          rps_input: 'Lista de RPs',
          items: 'Itens',
          file: 'Arquivo'
        };
        const translations = {
          'Field required': 'campo obrigatório',
          'String should have at least 3 characters': 'deve ter pelo menos 3 caracteres',
          'String should have at least 6 characters': 'deve ter pelo menos 6 caracteres',
          'Input should be a valid integer': 'deve ser um número inteiro'
        };
        return detail.map(item => {
          if (typeof item === 'string') return item;
          const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
          const label = fieldNames[field] || field || 'Campo';
          const msg = translations[item.msg] || item.msg || item.message || 'valor inválido';
          return `${label}: ${msg}`;
        }).join(' | ');
      }

      if (detail && typeof detail === 'object') {
        return detail.msg || detail.message || JSON.stringify(detail);
      }
      return fallback;
    }

    async function apiFetch(url, options = {}) {
      const res = await fetch(url, { credentials: 'same-origin', ...options });
      if (res.status === 401) {
        currentUser = null;
        showAuthPanel('Sua sessão expirou. Entre novamente.');
        throw new Error('Unauthorized');
      }
      return res;
    }

    async function refreshCurrentUser() {
      try {
        const res = await fetch('/api/auth/me', { credentials: 'same-origin' });
        if (!res.ok) return false;
        currentUser = await res.json();
        return true;
      } catch (err) {
        return false;
      }
    }

    function showAuthPanel(message = '') {
      document.getElementById('dashboard').classList.add('hidden');
      document.getElementById('auth-panel').classList.remove('hidden');
      document.getElementById('sse-indicator').classList.add('hidden');
      document.getElementById('user-indicator').classList.add('hidden');
      const logoutBtn = document.getElementById('btn-logout');
      if (logoutBtn) logoutBtn.classList.add('hidden');
      document.getElementById('admin-invite-area').classList.add('hidden');
      if (window.activeEventSource) {
        window.activeEventSource.close();
        window.activeEventSource = null;
      }
      const errorBox = document.getElementById('auth-error');
      if (message) {
        errorBox.textContent = message;
        errorBox.classList.remove('hidden');
      } else {
        errorBox.classList.add('hidden');
      }
    }

    function enterDashboard() {
      document.getElementById('auth-panel').classList.add('hidden');
      document.getElementById('dashboard').classList.remove('hidden');
      document.getElementById('sse-indicator').classList.remove('hidden');
      const userIndicator = document.getElementById('user-indicator');
      userIndicator.classList.remove('hidden');
      userIndicator.classList.add('flex');
      document.getElementById('user-name').innerText = currentUser.name || currentUser.username;
      const logoutBtn = document.getElementById('btn-logout');
      if (logoutBtn) logoutBtn.classList.remove('hidden');
      document.getElementById('admin-invite-area').classList.toggle('hidden', !currentUser.is_admin);

      loadCredentials();
      loadCatalog();
      loadJobs();
      setupSSE();
      setupFormListeners();
      loadAdminInvites();
    }

    // Carrega convites existentes para o administrador
    async function loadAdminInvites() {
      if (!currentUser || !currentUser.is_admin) return;
      // O histórico de convites pode ser consultado no painel administrativo futuro.
    }

    function setupAuthListeners() {
      document.getElementById('btn-show-register').addEventListener('click', () => {
        document.getElementById('auth-login-form').classList.add('hidden');
        document.getElementById('auth-register-form').classList.remove('hidden');
      });
      document.getElementById('btn-show-login').addEventListener('click', () => {
        document.getElementById('auth-register-form').classList.add('hidden');
        document.getElementById('auth-login-form').classList.remove('hidden');
      });

      document.getElementById('btn-login').addEventListener('click', async () => {
        const errorBox = document.getElementById('auth-error');
        errorBox.classList.add('hidden');
        try {
          const res = await fetch('/api/auth/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify({
              username: document.getElementById('auth-username').value,
              password: document.getElementById('auth-password').value
            })
          });
          if (!res.ok) {
            const err = await res.json();
            errorBox.textContent = formatApiError(err, 'Falha no login.');
            errorBox.classList.remove('hidden');
            return;
          }
          if (await refreshCurrentUser()) enterDashboard();
        } catch (err) {
          errorBox.textContent = 'Erro ao conectar com a API.';
          errorBox.classList.remove('hidden');
        }
      });

      document.getElementById('btn-register').addEventListener('click', async () => {
        const errorBox = document.getElementById('auth-error');
        errorBox.classList.add('hidden');
        try {
          const res = await fetch('/api/auth/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify({
              token: document.getElementById('auth-invite-token').value,
              username: document.getElementById('reg-username').value,
              password: document.getElementById('reg-password').value,
              name: document.getElementById('reg-name').value || undefined
            })
          });
          if (!res.ok) {
            const err = await res.json();
            errorBox.textContent = formatApiError(err, 'Falha no cadastro.');
            errorBox.classList.remove('hidden');
            return;
          }
          document.getElementById('auth-register-form').classList.add('hidden');
          document.getElementById('auth-login-form').classList.remove('hidden');
          document.getElementById('auth-username').value = document.getElementById('reg-username').value;
          document.getElementById('auth-password').value = '';
          errorBox.textContent = 'Usuário criado. Informe a senha para entrar.';
          errorBox.classList.remove('hidden');
        } catch (err) {
          errorBox.textContent = 'Erro ao conectar com a API.';
          errorBox.classList.remove('hidden');
        }
      });

      document.getElementById('btn-create-invite').addEventListener('click', async () => {
        const box = document.getElementById('invite-result');
        try {
          const res = await apiFetch('/api/admin/invites', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ expires_in_hours: 72, max_uses: 1 })
          });
          if (!res.ok) {
            const err = await res.json();
            alert(formatApiError(err, 'Falha ao gerar convite.'));
            return;
          }
          const invite = await res.json();
          lastInviteToken = invite.token || '';
          document.getElementById('invite-token').innerText = lastInviteToken;
          box.classList.remove('hidden');
        } catch (err) {
          if (err.message !== 'Unauthorized') alert('Erro ao gerar convite.');
        }
      });

      document.getElementById('btn-copy-invite').addEventListener('click', async () => {
        if (!lastInviteToken) return;
        const btn = document.getElementById('btn-copy-invite');
        const original = btn.innerHTML;
        try {
          if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(lastInviteToken);
          } else {
            const textarea = document.createElement('textarea');
            textarea.value = lastInviteToken;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            document.execCommand('copy');
            document.body.removeChild(textarea);
          }
          btn.innerHTML = '<i class="fa-solid fa-check mr-1"></i>Copiado';
        } catch (err) {
          btn.innerHTML = '<i class="fa-solid fa-xmark mr-1"></i>Falhou';
        }
        setTimeout(() => { btn.innerHTML = original; }, 1500);
      });
    }

    // Carrega Órgãos e Unidades de Destino
    async function loadCatalog() {
      try {
        const [orgRes, unRes] = await Promise.all([
          apiFetch('/api/catalog/orgaos'),
          apiFetch('/api/catalog/unidades')
        ]);
        const orgaos = await orgRes.json();
        const unidades = await unRes.json();

        // Valores padrão mais usados no dia a dia
        const orgSelect = document.getElementById('inc-origem-select');
        orgSelect.innerHTML = buildOptions(orgaos, 'FISP');

        const unSelect = document.getElementById('inc-destino-select');
        unSelect.innerHTML = buildOptions(unidades, 'UNIDADE DE PATRIMONIO');
      } catch (err) {
        console.error('Erro ao carregar catálogo:', err);
      }
    }

    // Gera as <option> marcando como selecionada a que contém o termo padrão
    function buildOptions(items, defaultTerm) {
      const normalizedTerm = defaultTerm.toUpperCase();
      let selectedIndex = -1;
      items.forEach((item, index) => {
        if (selectedIndex === -1 && item.nome.toUpperCase().includes(normalizedTerm)) {
          selectedIndex = index;
        }
      });
      if (selectedIndex === -1) selectedIndex = 0;
      return items.map((item, index) =>
        `<option value="${item.nome}"${index === selectedIndex ? ' selected' : ''}>${item.nome}</option>`
      ).join('');
    }

    // Carrega Contas / Credenciais cadastradas
    async function loadCredentials() {
      try {
        const res = await apiFetch('/api/credentials');
        const creds = await res.json();
        const incSelect = document.getElementById('inc-user-select');
        const recSelect = document.getElementById('rec-user-select');
        const sheetSelect = document.getElementById('sheet-user-select');

        const warning = document.getElementById('credential-warning');
        if (creds.length === 0) {
          const msg = '<option value="">Cadastre sua credencial do Governo Digital primeiro</option>';
          incSelect.innerHTML = msg;
          recSelect.innerHTML = msg;
          sheetSelect.innerHTML = msg;
          warning.classList.remove('hidden');
          return;
        }
        warning.classList.add('hidden');

        const options = creds.map(c => `<option value="${c.gov_username}">${c.gov_username}</option>`).join('');
        incSelect.innerHTML = options;
        recSelect.innerHTML = options;
        sheetSelect.innerHTML = options;
      } catch (err) {
        if (err.message !== 'Unauthorized') console.error('Erro ao carregar credenciais:', err);
      }
    }

    // Carrega Histórico de Jobs
    async function loadJobs() {
      try {
        const res = await apiFetch('/api/jobs?limit=50');
        const jobs = await res.json();
        const tbody = document.getElementById('jobs-table-body');

        if (jobs.length === 0) {
          tbody.innerHTML = '<tr><td colspan="6" class="py-4 text-center text-slate-400">Nenhum job executado ainda.</td></tr>';
          return;
        }

        tbody.innerHTML = jobs.map(j => {
          const st = statusLabels[j.status] || { label: j.status, class: 'bg-slate-100' };
          const progressPct = j.total_items > 0 ? Math.round((j.processed_items / j.total_items) * 100) : (j.status === 'completed' ? 100 : 0);
          return `
            <tr class="hover:bg-slate-50 cursor-pointer ${activeJobId === j.id ? 'bg-indigo-50/50' : ''}" onclick="selectJob(${j.id})">
              <td class="py-2.5 px-3 font-mono font-bold text-slate-700">#${j.id}</td>
              <td class="py-2.5 px-3 font-semibold uppercase text-slate-700">${j.task_type}</td>
              <td class="py-2.5 px-3 text-slate-600">${j.gov_username}</td>
              <td class="py-2.5 px-3">
                <span class="px-2 py-0.5 rounded-full text-[11px] font-semibold ${st.class}">${st.label}</span>
              </td>
              <td class="py-2.5 px-3">
                <div class="w-24 bg-slate-200 rounded-full h-2 overflow-hidden">
                  <div class="bg-indigo-600 h-2 rounded-full" style="width: ${progressPct}%"></div>
                </div>
                <span class="text-[10px] text-slate-500">${j.processed_items}/${j.total_items}</span>
              </td>
              <td class="py-2.5 px-3 text-right">
                <button class="text-indigo-600 hover:text-indigo-800 font-medium text-xs">Ver Detalhes</button>
              </td>
            </tr>
          `;
        }).join('');
      } catch (err) {
        console.error('Erro ao listar jobs:', err);
      }
    }

    // Seleciona um Job para Acompanhamento Detalhado
    async function selectJob(jobId) {
      activeJobId = jobId;
      const card = document.getElementById('job-detail-card');
      card.classList.remove('hidden');

      try {
        const res = await apiFetch(`/api/jobs/${jobId}`);
        const job = await res.json();
        renderJobDetail(job);
        cachedItems = job.items || [];
        renderItemsTable();
      } catch (err) {
        console.error('Erro ao carregar detalhes do job:', err);
      }
    }

    // Renderiza Cabeçalho e Barra de Progresso do Job
    function renderJobDetail(job) {
      document.getElementById('job-id-title').innerText = `Job #${job.id}`;
      document.getElementById('job-task-badge').innerText = job.task_type;
      document.getElementById('job-user-subtitle').innerHTML = `Executado por: <b>${job.gov_username}</b>`;

      const st = statusLabels[job.status] || { label: job.status, class: 'bg-slate-100' };
      const statusBadge = document.getElementById('job-status-badge');
      statusBadge.className = `text-xs font-semibold px-2.5 py-0.5 rounded-full ${st.class}`;
      statusBadge.innerText = st.label;

      const dryrunBadge = document.getElementById('job-dryrun-badge');
      if (job.dry_run) dryrunBadge.classList.remove('hidden');
      else dryrunBadge.classList.add('hidden');

      document.getElementById('job-current-step').innerHTML = `
        <i class="fa-solid fa-circle-notch animate-spin text-indigo-600 mr-1.5 ${job.status !== 'processing' ? 'hidden' : ''}"></i>
        <span>${job.current_step || 'Aguardando'}</span>
      `;

      const progressPct = job.total_items > 0 ? Math.round((job.processed_items / job.total_items) * 100) : (job.status === 'completed' ? 100 : 0);
      document.getElementById('job-progress-counter').innerText = `${job.processed_items} / ${job.total_items} (${progressPct}%)`;
      document.getElementById('job-progress-bar').style.width = `${progressPct}%`;

      document.getElementById('stat-success').innerText = job.success_items;
      document.getElementById('stat-failed').innerText = job.failed_items;
      document.getElementById('stat-total').innerText = job.total_items;

      const btnReprocess = document.getElementById('btn-reprocess-failed');
      if (job.failed_items > 0 && (job.status === 'completed_with_errors' || job.status === 'failed')) {
        btnReprocess.classList.remove('hidden');
        btnReprocess.onclick = () => reprocessJob(job.id);
      } else {
        btnReprocess.classList.add('hidden');
      }
    }

    // Renderiza a Tabela de Itens (RPs)
    function renderItemsTable() {
      const tbody = document.getElementById('items-table-body');
      let items = cachedItems;

      if (currentItemFilter === 'failed') items = items.filter(it => it.status === 'failed');
      if (currentItemFilter === 'success') items = items.filter(it => it.status === 'incorporated' || it.status === 'received');

      if (items.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" class="py-4 text-center text-slate-400">Nenhum item encontrado com o filtro atual.</td></tr>';
        return;
      }

      tbody.innerHTML = items.map(it => {
        const st = statusLabels[it.status] || { label: it.status, class: 'bg-slate-100' };
        return `
          <tr class="hover:bg-slate-50">
            <td class="py-2 px-3 font-mono font-medium text-slate-700">${it.item_identifier}</td>
            <td class="py-2 px-3 text-slate-600">${it.description_expected || '<span class="text-slate-400">-</span>'}</td>
            <td class="py-2 px-3">
              <span class="px-2 py-0.5 rounded text-[11px] font-semibold ${st.class}">${st.label}</span>
            </td>
            <td class="py-2 px-3 text-slate-600">
              ${it.error_message ? `<span class="text-rose-600 font-medium">${it.error_message}</span>` : '<span class="text-slate-400">-</span>'}
            </td>
          </tr>
        `;
      }).join('');
    }

    // Reprocessamento de Falhas
    async function reprocessJob(jobId) {
      if (!confirm('Deseja iniciar um novo job contendo apenas os itens que falharam?')) return;
      try {
        const res = await apiFetch(`/api/jobs/${jobId}/reprocess`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({})
        });
        if (res.ok) {
          const newJob = await res.json();
          selectJob(newJob.id);
          loadJobs();
        } else {
          const err = await res.json();
          alert(formatApiError(err, 'Falha ao solicitar reprocessamento.'));
        }
      } catch (err) {
        alert('Erro ao conectar com a API.');
      }
    }

    // Conexão SSE para Tempo Real
    function setupSSE() {
      if (window.activeEventSource) window.activeEventSource.close();
      const eventSource = new EventSource('/api/events');
      window.activeEventSource = eventSource;
      eventSource.onerror = () => {
        if (currentUser === null) eventSource.close();
      };
      eventSource.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data);
          // Se for evento referente ao job ativo na tela, atualiza imediatamente
          if (activeJobId && data.job_id === activeJobId) {
            selectJob(activeJobId);
          }
          // Atualiza a tabela de histórico caso ocorra mudança
          loadJobs();
        } catch (err) {
          console.error('Erro processando evento SSE:', err);
        }
      };
    }

    // Listeners dos Formulários
    function setupFormListeners() {
      if (window.formsConfigured) return;
      window.formsConfigured = true;

      // Salvar Credencial (somente a do próprio usuário)
      document.getElementById('form-credential').addEventListener('submit', async (e) => {
        e.preventDefault();
        const username = document.getElementById('cred-username').value;
        const password = document.getElementById('cred-password').value;

        try {
          const res = await apiFetch('/api/credentials', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ gov_username: username, password: password })
          });
          if (res.ok) {
            alert('Credencial salva com sucesso!');
            document.getElementById('cred-password').value = '';
            loadCredentials();
          } else {
            const err = await res.json();
            alert(formatApiError(err, 'Erro ao salvar credencial.'));
          }
        } catch (err) {
          if (err.message !== 'Unauthorized') alert('Erro na requisição.');
        }
      });

      // Preview da planilha ao selecionar arquivo
      document.getElementById('sheet-file').addEventListener('change', async (e) => {
        const file = e.target.files[0];
        cachedSpreadsheetItems = [];
        document.getElementById('sheet-start-btn').disabled = true;

        if (!file) {
          document.getElementById('sheet-preview-empty').classList.remove('hidden');
          document.getElementById('sheet-preview-container').classList.add('hidden');
          return;
        }

        const formData = new FormData();
        formData.append('file', file);

        try {
          const res = await apiFetch('/api/jobs/parse-spreadsheet', { method: 'POST', body: formData });
          if (!res.ok) {
            const err = await res.json();
            alert(formatApiError(err, 'Falha ao ler planilha.'));
            return;
          }

          const preview = await res.json();
          cachedSpreadsheetItems = preview.items;
          document.getElementById('sheet-preview-empty').classList.add('hidden');
          document.getElementById('sheet-preview-container').classList.remove('hidden');
          document.getElementById('sheet-summary').innerText =
            `${preview.total_items} itens · ${preview.group_count} descrições diferentes`;
          document.getElementById('sheet-invalid-warning').innerText =
            preview.invalid_rows.length ? `${preview.invalid_rows.length} linha(s) ignorada(s)` : '';

          document.getElementById('sheet-preview-body').innerHTML = preview.items.slice(0, 50).map(item =>
            `<tr><td class="py-1.5 px-2 font-mono text-slate-700">${item.rp}</td><td class="py-1.5 px-2 text-slate-600">${item.description || '-'}</td></tr>`
          ).join('');

          document.getElementById('sheet-start-btn').disabled = cachedSpreadsheetItems.length === 0;
        } catch (err) {
          alert('Erro ao processar a planilha.');
        }
      });

      // Submeter planilha com itens multi-descrição
      document.getElementById('form-spreadsheet').addEventListener('submit', async (e) => {
        e.preventDefault();
        if (cachedSpreadsheetItems.length === 0) return;

        const payload = {
          task_type: 'incorporar',
          items: cachedSpreadsheetItems,
          origem: document.getElementById('inc-origem-select').value,
          ntermo: document.getElementById('inc-ntermo').value,
          destino: document.getElementById('inc-destino-select').value,
          dry_run: document.getElementById('dry-run-toggle').checked
        };

        try {
          const res = await apiFetch('/api/jobs/batch', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          if (res.ok) {
            const newJob = await res.json();
            selectJob(newJob.id);
            loadJobs();
          } else {
            const err = await res.json();
            alert(formatApiError(err, 'Erro ao criar job em lote.'));
          }
        } catch (err) {
          alert('Erro de conexão.');
        }
      });

      // Submeter Incorporação
      document.getElementById('form-incorporate').addEventListener('submit', async (e) => {
        e.preventDefault();
        const payload = {
          task_type: 'incorporar',
          origem: document.getElementById('inc-origem-select').value,
          ntermo: document.getElementById('inc-ntermo').value,
          descricao: document.getElementById('inc-descricao').value,
          destino: document.getElementById('inc-destino-select').value,
          rps_input: document.getElementById('inc-rps-input').value,
          dry_run: document.getElementById('dry-run-toggle').checked
        };

        try {
          const res = await apiFetch('/api/jobs', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          if (res.ok) {
            const newJob = await res.json();
            selectJob(newJob.id);
            loadJobs();
          } else {
            const err = await res.json();
            alert(formatApiError(err, 'Erro ao criar job.'));
          }
        } catch (err) {
          alert('Erro de conexão.');
        }
      });

      // Submeter Recebimento
      document.getElementById('form-receive').addEventListener('submit', async (e) => {
        e.preventDefault();
        const payload = {
          task_type: 'receber',
          dry_run: document.getElementById('dry-run-toggle').checked
        };

        try {
          const res = await apiFetch('/api/jobs', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          if (res.ok) {
            const newJob = await res.json();
            selectJob(newJob.id);
            loadJobs();
          } else {
            const err = await res.json();
            alert(formatApiError(err, 'Erro ao criar job de recebimento.'));
          }
        } catch (err) {
          alert('Erro de conexão.');
        }
      });

      // Botão Atualizar Histórico
      document.getElementById('btn-refresh-history').addEventListener('click', loadJobs);

      // Filtros de Itens
      document.querySelectorAll('.filter-item-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
          document.querySelectorAll('.filter-item-btn').forEach(b => {
            b.classList.remove('bg-indigo-50', 'text-indigo-700', 'font-medium');
            b.classList.add('text-slate-500');
          });
          e.target.classList.add('bg-indigo-50', 'text-indigo-700', 'font-medium');
          e.target.classList.remove('text-slate-500');
          currentItemFilter = e.target.dataset.filter;
          renderItemsTable();
        });
      });
    }
  </script>
</body>
</html>
"""
    return HTMLResponse(content=html_content)
