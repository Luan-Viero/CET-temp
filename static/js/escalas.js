// ====================== ESCALAS COM PAGINAÇÃO (VERSÃO CORRIGIDA) ======================

let paginaTecnicos = 1;
let totalPaginasTecnicos = 1;
let paginaSupervisores = 1;
let totalPaginasSupervisores = 1;
const ITENS_POR_PAGINA = 10;

let tabEscalasAtiva = 'tecnicos';

// ====================== FUNÇÕES AUXILIARES ======================
function obterDatasPorMes(mesInput) {
    if (!mesInput) return { start_date: null, end_date: null };
    const [ano, mes] = mesInput.split('-');
    const start_date = `${ano}-${mes}-01`;
    const ultimoDia = new Date(ano, mes, 0).getDate();
    const end_date = `${ano}-${mes}-${ultimoDia}`;
    return { start_date, end_date };
}

function getSupervisorNaData(dataStr) {
    if (!dataStr) return '—';
    const plantaoSup = plantoes.find(p => 
        p.tipo === 'Supervisor' && 
        dataStr >= p.data_inicio && 
        dataStr <= p.data_fim
    );
    if (plantaoSup && plantaoSup.supervisor_id) {
        const sup = supervisores.find(s => s.id === plantaoSup.supervisor_id);
        return sup ? sup.nome : '—';
    }
    return '—';
}

function inicializarSeletorEscalas() {
    const escalaMes = document.getElementById('escalaMes');
    if (escalaMes) {
        const agora = new Date();
        escalaMes.value = `${agora.getFullYear()}-${String(agora.getMonth() + 1).padStart(2, '0')}`;
    }
}

// ====================== ALTERNAR ABAS ======================
function ativarTabEscalas(tab) {
    tabEscalasAtiva = tab;
    document.getElementById('tabTecnicosBtn').classList.toggle('active', tab === 'tecnicos');
    document.getElementById('tabSupervisoresBtn').classList.toggle('active', tab === 'supervisores');
    document.getElementById('tabTecnicosContent').style.display = tab === 'tecnicos' ? 'block' : 'none';
    document.getElementById('tabSupervisoresContent').style.display = tab === 'supervisores' ? 'block' : 'none';

    if (tab === 'tecnicos') carregarPlantoesTecnicos(1);
    else carregarPlantoesSupervisores(1);
}

// ====================== PLANTÕES TÉCNICOS ======================
async function carregarPlantoesTecnicos(page = 1) {
    paginaTecnicos = page;
    const mesInput = document.getElementById('escalaMes').value;
    const { start_date, end_date } = obterDatasPorMes(mesInput);

    let url = `${API_BASE}/plantoes?page=${page}&per_page=${ITENS_POR_PAGINA}&tipo=P1&tipo=P2&tipo=PK&tipo=FC`;
    if (start_date && end_date) url += `&start_date=${start_date}&end_date=${end_date}`;

    const tabelaBody = document.querySelector('#tabelaPlantoes tbody');
    if (tabelaBody) tabelaBody.innerHTML = '<tr><td colspan="7" style="text-align:center;">Carregando...</td></tr>';

    try {
        const response = await fetch(url);
        const data = await response.json();

        if (!response.ok) throw new Error(data.error || 'Erro ao carregar');

        totalPaginasTecnicos = data.pages || 1;
        renderTabelaTecnicos(data.itens || []);
        renderPaginacao('tecnicos', data.page || 1, totalPaginasTecnicos);
    } catch (err) {
        console.error(err);
        if (tabelaBody) tabelaBody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:#ef4444;">Erro ao carregar dados</td></tr>';
    }
}

function renderTabelaTecnicos(plantoesItens) {
    const hoje = new Date(); hoje.setHours(0,0,0,0);
    let html = `<thead><tr><th>Data</th><th>Tipo</th><th>Equipe</th><th>Técnicos</th><th>Supervisor</th><th>Status</th><th>Ações</th></tr></thead><tbody>`;

    if (plantoesItens.length === 0) {
        html += `<tr><td colspan="7" style="text-align:center;padding:40px;color:#64748b;">Nenhum plantão encontrado.</td></tr>`;
    } else {
        for (const p of plantoesItens) {
            const ehPassado = new Date(p.data) < hoje;
            const eq = equipes.find(e => e.id === p.equipe_id);
            const supNome = getSupervisorNaData(p.data);
            const tecNomes = (p.tecnicos_ids || []).map(id => tecnicos.find(t => t.id === id)?.nome || '?').join(', ');

            const dataBR = p.data ? p.data.split("-").reverse().join("/") : '-';
            const disabled = ehPassado ? 'disabled style="opacity:0.5;"' : '';
            const CLASSE_POR_TIPO = {
                P1: 'tipo-p1',
                P2: 'tipo-p2',
                PK: 'tipo-pk',
                FC: 'tipo-fc',
            };

            html += `
                <tr ${ehPassado ? 'style="background:#f8fafc;"' : ''}>
                    <td><strong>${dataBR}</strong></td>
                    <td><span class="${CLASSE_POR_TIPO[p.tipo]}">${p.tipo}</span></td>
                    <td>${eq ? `Equipe ${eq.numero}` : '-'}</td>
                    <td>${tecNomes || '—'}</td>
                    <td>${supNome}</td>
                    <td><span class="badge badge-success">${p.status || 'agendado'}</span></td>
                    <td>
                        <button class="btn btn-outline" onclick="abrirModalTrocaPlantao('${p.id}')" ${disabled}><i class="fas fa-exchange-alt"></i></button>
                        <button class="btn btn-outline" onclick="editarPlantao('${p.id}')" ${disabled}><i class="fas fa-edit"></i></button>
                        <button class="btn btn-danger" onclick="excluirPlantao('${p.id}')" ${disabled}><i class="fas fa-trash"></i></button>
                    </td>
                </tr>`;
        }
    }
    html += `</tbody>`;
    document.getElementById('tabelaPlantoes').innerHTML = html;
}

// ====================== EXCLUSÃO CORRIGIDA ======================
async function excluirPlantao(id) {
    if (!id) return toast("ID inválido", "danger");

    if (!confirm("Tem certeza que deseja excluir este plantão?")) return;

    try {
        console.log(`Tentando excluir plantão ID: ${id}`); // debug
        const res = await fetchAPI(`/plantoes/${id}`, 'DELETE');
        toast(res.message || "Plantão excluído com sucesso!", "success");

        await atualizarDadosGerais();

        if (tabEscalasAtiva === 'tecnicos') {
            carregarPlantoesTecnicos(paginaTecnicos);
        } else {
            carregarPlantoesSupervisores(paginaSupervisores);
        }
        if (typeof renderCronograma === 'function') renderCronograma();
    } catch (err) {
        console.error("Erro na exclusão:", err);
        toast(err.message || "Não foi possível excluir o plantão", "danger");
    }
}

async function excluirPlantaoSupervisor(id) {
    await excluirPlantao(id); // reutiliza a mesma função
}

// ====================== RESTANTE DO CÓDIGO (mantido) ======================
async function carregarPlantoesSupervisores(page = 1) {
    paginaSupervisores = page;
    const mesInput = document.getElementById('escalaMes').value;
    const { start_date, end_date } = obterDatasPorMes(mesInput);

    let url = `${API_BASE}/plantoes?page=${page}&per_page=${ITENS_POR_PAGINA}&tipo=Supervisor`;
    if (start_date && end_date) url += `&start_date=${start_date}&end_date=${end_date}`;

    const tabelaBody = document.querySelector('#tabelaPlantoesSupervisor tbody');
    if (tabelaBody) tabelaBody.innerHTML = '<tr><td colspan="6" style="text-align:center;">Carregando...</td></tr>';

    try {
        const data = await fetchAPI(url.replace(API_BASE, ''));
        totalPaginasSupervisores = data.pages || 1;
        renderTabelaSupervisores(data.itens || []);
        renderPaginacao('supervisores', data.page || 1, totalPaginasSupervisores);
    } catch (err) {
        console.error(err);
        const tbody = document.querySelector('#tabelaPlantoesSupervisor tbody');
        if (tbody) tbody.innerHTML = '<tr><td colspan="6" style="text-align:center; color:#ef4444;">Erro ao carregar</td></tr>';
    }
}

function renderTabelaSupervisores(plantoesItens) {
    const hoje = new Date(); hoje.setHours(0,0,0,0);
    let html = `<thead><tr><th>Período</th><th>Início</th><th>Fim</th><th>Supervisor</th><th>Origem</th><th>Ações</th></tr></thead><tbody>`;

    if (plantoesItens.length === 0) {
        html += `<tr><td colspan="6" style="text-align:center;padding:40px;color:#64748b;">Nenhum plantão de supervisor encontrado.</td></tr>`;
    } else {
        for (const p of plantoesItens) {
            const ehPassado = new Date(p.data_fim) < hoje;
            const supervisor = supervisores.find(s => s.id === p.supervisor_id);
            const dataInicioBR = p.data_inicio ? p.data_inicio.split("-").reverse().join("/") : '-';
            const dataFimBR = p.data_fim ? p.data_fim.split("-").reverse().join("/") : '-';
            const disabled = ehPassado ? 'disabled style="opacity:0.5;"' : '';

            html += `
                <tr ${ehPassado ? 'style="background:#f8fafc;"' : ''}>
                    <td><strong>${dataInicioBR} a ${dataFimBR}</strong></td>
                    <td>${dataInicioBR}</td>
                    <td>${dataFimBR}</td>
                    <td>${supervisor ? supervisor.nome : '—'}</td>
                    <td>${p.gerado_automaticamente ? 'Automático' : 'Manual'}</td>
                    <td>
                        <button class="btn btn-outline" onclick="editarPlantaoSupervisor('${p.id}')" ${disabled}><i class="fas fa-edit"></i></button>
                        <button class="btn btn-danger" onclick="excluirPlantaoSupervisor('${p.id}')" ${disabled}><i class="fas fa-trash"></i></button>
                    </td>
                </tr>`;
        }
    }
    html += `</tbody>`;
    document.getElementById('tabelaPlantoesSupervisor').innerHTML = html;
}

// Paginação (mantida simplificada)
function renderPaginacao(tipo, paginaAtual, totalPaginas) {
    const containerId = tipo === 'tecnicos' ? 'paginacaoTecnicos' : 'paginacaoSupervisores';
    const container = document.getElementById(containerId);
    if (!container || totalPaginas <= 1) { container.innerHTML = ''; return; }

    let html = `<div class="paginacao-wrapper">
        <button onclick="mudarPagina${tipo==='tecnicos'?'Tecnicos':'Supervisores'}(1)">«</button>
        <button onclick="mudarPagina${tipo==='tecnicos'?'Tecnicos':'Supervisores'}(-1)">‹</button>
        <span>Página ${paginaAtual} de ${totalPaginas}</span>
        <button onclick="mudarPagina${tipo==='tecnicos'?'Tecnicos':'Supervisores'}(1)">›</button>
        <button onclick="mudarPagina${tipo==='tecnicos'?'Tecnicos':'Supervisores'}('total')">»</button>
    </div>`;
    container.innerHTML = html;
}
// ====================== NAVEGAÇÃO ENTRE MESES ======================
function mudarMesEscalas(delta) {
    const input = document.getElementById('escalaMes');
    let [ano, mes] = input.value.split('-').map(Number);
    mes += delta;
    if (mes > 12) { mes = 1; ano++; }
    if (mes < 1) { mes = 12; ano--; }
    input.value = `${ano}-${String(mes).padStart(2,'0')}`;
    
    // Recarrega a aba ativa
    if (tabEscalasAtiva === 'tecnicos') carregarPlantoesTecnicos(1);
    else carregarPlantoesSupervisores(1);
}

// ====================== FILTRO POR DATA ESPECÍFICA ======================
let filtroDataAtivo = null; // armazena a data selecionada (YYYY-MM-DD)

function aplicarFiltroData() {
    const dataInput = document.getElementById('filtroDataEspecifica').value;
    if (!dataInput) {
        toast('Selecione uma data', 'warning');
        return;
    }
    filtroDataAtivo = dataInput;
    
    // Recarrega a aba ativa com o filtro de data
    if (tabEscalasAtiva === 'tecnicos') carregarPlantoesTecnicos(1, dataInput);
    else carregarPlantoesSupervisores(1, dataInput);
}

function limparFiltroData() {
    filtroDataAtivo = null;
    document.getElementById('filtroDataEspecifica').value = '';
    
    // Recarrega sem filtro (usando o mês atual)
    if (tabEscalasAtiva === 'tecnicos') carregarPlantoesTecnicos(1);
    else carregarPlantoesSupervisores(1);
}

// ====================== MODIFICAR AS FUNÇÕES DE CARREGAMENTO PARA ACEITAR DATA ======================
async function carregarPlantoesTecnicos(page = 1, dataEspecifica = null) {
    paginaTecnicos = page;
    let url = `${API_BASE}/plantoes?page=${page}&per_page=${ITENS_POR_PAGINA}&tipo=P1&tipo=P2`;
    
    if (dataEspecifica) {
        // Filtro por data exata (para técnicos)
        url += `&data=${dataEspecifica}`;
    } else {
        const mesInput = document.getElementById('escalaMes').value;
        const { start_date, end_date } = obterDatasPorMes(mesInput);
        if (start_date && end_date) url += `&start_date=${start_date}&end_date=${end_date}`;
    }
    
    const tabelaBody = document.querySelector('#tabelaPlantoes tbody');
    if (tabelaBody) tabelaBody.innerHTML = '<tr><td colspan="7" style="text-align:center;">Carregando...</td></tr>';
    
    try {
        const response = await fetch(url);
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Erro ao carregar');
        
        totalPaginasTecnicos = data.pages || 1;
        renderTabelaTecnicos(data.itens || []);
        renderPaginacao('tecnicos', data.page || 1, totalPaginasTecnicos);
    } catch (err) {
        console.error(err);
        if (tabelaBody) tabelaBody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:#ef4444;">Erro ao carregar dados</td></tr>';
    }
}

async function carregarPlantoesSupervisores(page = 1, dataEspecifica = null) {
    paginaSupervisores = page;
    let url = `${API_BASE}/plantoes?page=${page}&per_page=${ITENS_POR_PAGINA}&tipo=Supervisor`;
    
    if (dataEspecifica) {
        // Para supervisor, data específica é interpretada como intervalo [data, data+1 dia?]
        // Melhor: filtrar por data_inicio <= data e data_fim >= data
        url += `&start_date=${dataEspecifica}&end_date=${dataEspecifica}`;
    } else {
        const mesInput = document.getElementById('escalaMes').value;
        const { start_date, end_date } = obterDatasPorMes(mesInput);
        if (start_date && end_date) url += `&start_date=${start_date}&end_date=${end_date}`;
    }
    
    const tabelaBody = document.querySelector('#tabelaPlantoesSupervisor tbody');
    if (tabelaBody) tabelaBody.innerHTML = '<tr><td colspan="6" style="text-align:center;">Carregando...</td></tr>';
    
    try {
        const data = await fetchAPI(url.replace(API_BASE, ''));
        totalPaginasSupervisores = data.pages || 1;
        renderTabelaSupervisores(data.itens || []);
        renderPaginacao('supervisores', data.page || 1, totalPaginasSupervisores);
    } catch (err) {
        console.error(err);
        const tbody = document.querySelector('#tabelaPlantoesSupervisor tbody');
        if (tbody) tbody.innerHTML = '<tr><td colspan="6" style="text-align:center; color:#ef4444;">Erro ao carregar</td></tr>';
    }
}
function mudarPaginaTecnicos(delta) {
    let novaPagina = paginaTecnicos;
    if (delta === 'total') novaPagina = totalPaginasTecnicos;
    else if (delta === -1) novaPagina = Math.max(1, paginaTecnicos - 1);
    else if (delta === 1) novaPagina = Math.min(totalPaginasTecnicos, paginaTecnicos + 1);
    else if (typeof delta === 'number') novaPagina = Math.min(totalPaginasTecnicos, Math.max(1, delta));
    
    if (novaPagina !== paginaTecnicos) {
        carregarPlantoesTecnicos(novaPagina, filtroDataAtivo);
    }
}

function mudarPaginaSupervisores(delta) {
    let novaPagina = paginaSupervisores;
    if (delta === 'total') novaPagina = totalPaginasSupervisores;
    else if (delta === -1) novaPagina = Math.max(1, paginaSupervisores - 1);
    else if (delta === 1) novaPagina = Math.min(totalPaginasSupervisores, paginaSupervisores + 1);
    else if (typeof delta === 'number') novaPagina = Math.min(totalPaginasSupervisores, Math.max(1, delta));
    
    if (novaPagina !== paginaSupervisores) {
        carregarPlantoesSupervisores(novaPagina, filtroDataAtivo);
    }
}
function renderPaginacao(tipo, paginaAtual, totalPaginas) {
    const containerId = tipo === 'tecnicos' ? 'paginacaoTecnicos' : 'paginacaoSupervisores';
    const container = document.getElementById(containerId);
    if (!container) return;
    if (totalPaginas <= 1) {
        container.innerHTML = '';
        return;
    }
    
    let html = `<div class="paginacao-wrapper" style="display:flex; justify-content:center; gap:8px; margin-top:20px;">
        <button class="btn-pag" onclick="mudarPagina${tipo==='tecnicos'?'Tecnicos':'Supervisores'}(1)" ${paginaAtual===1 ? 'disabled' : ''}>&laquo;</button>
        <button class="btn-pag" onclick="mudarPagina${tipo==='tecnicos'?'Tecnicos':'Supervisores'}(-1)" ${paginaAtual===1 ? 'disabled' : ''}>&lsaquo;</button>
        <span style="padding:6px 12px; background:#f1f5f9; border-radius:8px;">Página ${paginaAtual} de ${totalPaginas}</span>
        <button class="btn-pag" onclick="mudarPagina${tipo==='tecnicos'?'Tecnicos':'Supervisores'}(1)" ${paginaAtual===totalPaginas ? 'disabled' : ''}>&rsaquo;</button>
        <button class="btn-pag" onclick="mudarPagina${tipo==='tecnicos'?'Tecnicos':'Supervisores'}('total')" ${paginaAtual===totalPaginas ? 'disabled' : ''}>&raquo;</button>
    </div>`;
    container.innerHTML = html;
}
function inicializarSeletorEscalas() {
    const escalaMes = document.getElementById('escalaMes');
    if (escalaMes) {
        const agora = new Date();
        escalaMes.value = `${agora.getFullYear()}-${String(agora.getMonth() + 1).padStart(2, '0')}`;
        
        // Adiciona evento para quando o usuário mudar o mês manualmente
        escalaMes.addEventListener('change', () => {
            filtroDataAtivo = null; // limpa filtro de data
            document.getElementById('filtroDataEspecifica').value = '';
            if (tabEscalasAtiva === 'tecnicos') carregarPlantoesTecnicos(1);
            else carregarPlantoesSupervisores(1);
        });
    }
}

// ====================== CACHE PARA SUPERVISORES ======================
let plantoesSupervisoresCache = [];

// ====================== FUNÇÕES DE EDIÇÃO ======================
window.editarPlantao = function(plantaoId) {
    if (typeof abrirModalPlantao === 'function') {
        abrirModalPlantao(plantaoId);
    } else {
        console.error('abrirModalPlantao não está definida');
        toast('Erro interno: função de edição não disponível', 'danger');
    }
};

window.editarPlantaoSupervisor = function(plantaoId) {
    window.editarPlantao(plantaoId);
};

// ====================== ATUALIZAR getSupervisorNaData ======================
function getSupervisorNaData(dataStr) {
    if (!dataStr) return '—';
    const plantaoSup = plantoesSupervisoresCache.find(p => 
        dataStr >= p.data_inicio && dataStr <= p.data_fim
    );
    if (plantaoSup && plantaoSup.supervisor_id) {
        const sup = supervisores.find(s => s.id === plantaoSup.supervisor_id);
        return sup ? sup.nome : '—';
    }
    return '—';
}

// ====================== MODIFICAR carregarPlantoesTecnicos ======================
async function carregarPlantoesTecnicos(page = 1, dataEspecifica = null) {
    paginaTecnicos = page;
    let url = `${API_BASE}/plantoes?page=${page}&per_page=${ITENS_POR_PAGINA}&tipo=P1&tipo=P2&tipo=PK&tipo=FC`;
    
    let start_date, end_date;
    if (dataEspecifica) {
        url += `&data=${dataEspecifica}`;
        start_date = dataEspecifica;
        end_date = dataEspecifica;
    } else {
        const mesInput = document.getElementById('escalaMes').value;
        const datas = obterDatasPorMes(mesInput);
        start_date = datas.start_date;
        end_date = datas.end_date;
        if (start_date && end_date) url += `&start_date=${start_date}&end_date=${end_date}`;
    }
    
    const tabelaBody = document.querySelector('#tabelaPlantoes tbody');
    if (tabelaBody) tabelaBody.innerHTML = '<tr><td colspan="7" style="text-align:center;">Carregando...</td></tr>';
    
    try {
        // 1. Carregar plantões técnicos
        const response = await fetch(url);
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Erro ao carregar');
        
        // 2. Carregar plantões de supervisor no mesmo período (para o cache)
        if (start_date && end_date) {
            const supUrl = `${API_BASE}/plantoes?tipo=Supervisor&start_date=${start_date}&end_date=${end_date}&per_page=100`;
            const supResponse = await fetch(supUrl);
            const supData = await supResponse.json();
            plantoesSupervisoresCache = supData.itens || [];
        } else {
            plantoesSupervisoresCache = [];
        }
        
        totalPaginasTecnicos = data.pages || 1;
        renderTabelaTecnicos(data.itens || []);
        renderPaginacao('tecnicos', data.page || 1, totalPaginasTecnicos);
    } catch (err) {
        console.error(err);
        if (tabelaBody) tabelaBody.innerHTML = '<tr><td colspan="7" style="text-align:center; color:#ef4444;">Erro ao carregar dados</td></tr>';
    }
}

// ====================== MODIFICAR carregarPlantoesSupervisores ======================
async function carregarPlantoesSupervisores(page = 1, dataEspecifica = null) {
    paginaSupervisores = page;
    let url = `${API_BASE}/plantoes?page=${page}&per_page=${ITENS_POR_PAGINA}&tipo=Supervisor`;
    
    let start_date, end_date;
    if (dataEspecifica) {
        url += `&start_date=${dataEspecifica}&end_date=${dataEspecifica}`;
        start_date = dataEspecifica;
        end_date = dataEspecifica;
    } else {
        const mesInput = document.getElementById('escalaMes').value;
        const datas = obterDatasPorMes(mesInput);
        start_date = datas.start_date;
        end_date = datas.end_date;
        if (start_date && end_date) url += `&start_date=${start_date}&end_date=${end_date}`;
    }
    
    const tabelaBody = document.querySelector('#tabelaPlantoesSupervisor tbody');
    if (tabelaBody) tabelaBody.innerHTML = '<tr><td colspan="6" style="text-align:center;">Carregando...</td></tr>';
    
    try {
        const data = await fetchAPI(url.replace(API_BASE, ''));
        // Atualiza o cache com os supervisores do período
        plantoesSupervisoresCache = data.itens || [];
        totalPaginasSupervisores = data.pages || 1;
        renderTabelaSupervisores(data.itens || []);
        renderPaginacao('supervisores', data.page || 1, totalPaginasSupervisores);
    } catch (err) {
        console.error(err);
        const tbody = document.querySelector('#tabelaPlantoesSupervisor tbody');
        if (tbody) tbody.innerHTML = '<tr><td colspan="6" style="text-align:center; color:#ef4444;">Erro ao carregar</td></tr>';
    }
}
// Exportações
window.ativarTabEscalas = ativarTabEscalas;
window.carregarPlantoesTecnicos = carregarPlantoesTecnicos;
window.carregarPlantoesSupervisores = carregarPlantoesSupervisores;
window.excluirPlantao = excluirPlantao;
window.excluirPlantaoSupervisor = excluirPlantaoSupervisor;
window.inicializarSeletorEscalas = inicializarSeletorEscalas;
window.getSupervisorNaData = getSupervisorNaData;
window.mudarMesEscalas = mudarMesEscalas;
window.aplicarFiltroData = aplicarFiltroData;
window.limparFiltroData = limparFiltroData;
window.mudarPaginaTecnicos = mudarPaginaTecnicos;
window.mudarPaginaSupervisores = mudarPaginaSupervisores;