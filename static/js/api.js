const API_BASE = '/api';

async function fetchAPI(endpoint, method = 'GET', body = null) {
    let url = `${API_BASE}${endpoint.startsWith('/') ? '' : '/'}${endpoint}`;
    url = url.replace(/\/api\/api\//, '/api/');
    const options = {
        method: method,
        headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }
    };
    if (body) options.body = JSON.stringify(body);
    try {
        const response = await fetch(url, options);
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.error || `HTTP ${response.status}`);
        }
        return await response.json();
    } catch (error) {
        console.error(`Erro na API ${method} ${url}:`, error);
        toast(`Erro: ${error.message}`, "danger");
        throw error;
    }
}

// Dados globais
let supervisores = [];
let equipes = [];
let tecnicos = [];
let plantoes = [];
let ausencias = [];
let trocas = [];

async function atualizarDadosGerais() {
    try {
        const [sup, eq, tec, aus] = await Promise.all([
    fetchAPI('/supervisores').catch(() => []),
    fetchAPI('/equipes').catch(() => []),
    fetchAPI('/tecnicos').catch(() => []),
    fetchAPI('/ausencias').catch(() => ({}))
]);
supervisores = sup;
equipes = eq;
tecnicos = tec;
// Extraia o array real – se a resposta já for um array, use-a; senão, pegue a propriedade 'itens'
ausencias = Array.isArray(aus) ? aus : (aus.itens || []);
        // plantoes NÃO é mais carregado globalmente
        console.log(`Dados carregados | Sup: ${supervisores.length} | Eq: ${equipes.length} | Tec: ${tecnicos.length} | Ausências: ${ausencias.length}`);
        return true;
    } catch(e) {
        console.error(e);
        toast('Erro ao carregar dados do servidor', 'danger');
        return false;
    }
}
// Nova função auxiliar para buscar plantões por período
async function carregarPlantoesPorPeriodo(start_date, end_date) {
    // Remove page e per_page para evitar erro
    let url = `/plantoes?start_date=${start_date}&end_date=${end_date}&per_page=100`;
    const data = await fetchAPI(url);
    if (data.itens) return data.itens;
    return data;
}

function getEquipeNumero(equipeId) {
    if (!equipeId) return '';
    const eq = equipes.find(e => e.id === equipeId);
    return eq ? eq.numero : '?';
}

function getEquipeNome(eq) {
    return eq ? `Equipe ${eq.numero}` : 'Sem equipe';
}