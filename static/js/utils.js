// ====================== TOAST MELHORADO ======================
function toast(mensagem, tipo = 'success') {
    let container = document.getElementById('toastContainer');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toastContainer';
        container.style.position = 'fixed';
        container.style.bottom = '30px';
        container.style.right = '30px';
        container.style.display = 'flex';
        container.style.flexDirection = 'column';
        container.style.gap = '10px';
        container.style.zIndex = '9999';
        container.style.maxHeight = '70vh';
        container.style.overflowY = 'auto';
        document.body.appendChild(container);
    }
    const t = document.createElement('div');
    t.className = `toast ${tipo}`;
    t.style.opacity = '0';
    t.style.transform = 'translateY(20px)';
    t.style.transition = 'all 0.3s ease';
    let icone = tipo === 'success' ? 'check-circle' : (tipo === 'danger' ? 'exclamation-circle' : 'exclamation-triangle');
    t.innerHTML = `<i class="fas fa-${icone}"></i> ${mensagem}`;
    container.appendChild(t);
    setTimeout(() => { t.style.opacity = '1'; t.style.transform = 'translateY(0)'; }, 10);
    setTimeout(() => {
        t.style.opacity = '0';
        t.style.transform = 'translateY(20px)';
        setTimeout(() => t.remove(), 300);
    }, 4000);
}

// ====================== FORMATAÇÃO DE DATAS ======================
function formatarDataBR(dataStr) {
    if (!dataStr) return '';
    if (dataStr.includes('/')) return dataStr;
    const [ano, mes, dia] = dataStr.split('-');
    return `${dia}/${mes}/${ano}`;
}

function formatarDataHoraBR(dataStr) {
    if (!dataStr) return '';
    const data = new Date(dataStr);
    if (isNaN(data.getTime())) return dataStr;
    const dia = String(data.getDate()).padStart(2, '0');
    const mes = String(data.getMonth() + 1).padStart(2, '0');
    const ano = data.getFullYear();
    const hora = String(data.getHours()).padStart(2, '0');
    const min = String(data.getMinutes()).padStart(2, '0');
    return `${dia}/${mes}/${ano} ${hora}:${min}`;
}

// ====================== FERIADOS (BRASILAPI) ======================
let feriadosCache = {};

async function carregarFeriados(ano) {
    if (feriadosCache[ano]) return feriadosCache[ano];
    try {
        const response = await fetch(`https://brasilapi.com.br/api/feriados/v1/${ano}`);
        if (!response.ok) throw new Error('Falha na API');
        const feriados = await response.json();
        feriadosCache[ano] = feriados;
        console.log(`${feriados.length} feriados carregados para ${ano}`);
        return feriados;
    } catch (e) {
        console.warn("Erro ao buscar feriados:", e);
        feriadosCache[ano] = [
            { date: `${ano}-01-01`, name: "Confraternização Universal" },
            { date: `${ano}-04-21`, name: "Tiradentes" },
            { date: `${ano}-05-01`, name: "Dia do Trabalho" },
            { date: `${ano}-09-07`, name: "Independência do Brasil" },
            { date: `${ano}-10-12`, name: "Nossa Senhora Aparecida" },
            { date: `${ano}-11-02`, name: "Finados" },
            { date: `${ano}-11-15`, name: "Proclamação da República" },
            { date: `${ano}-12-25`, name: "Natal" }
        ];
        return feriadosCache[ano];
    }
}

function ehFeriado(dataStr) {
    const ano = dataStr.substring(0, 4);
    const feriados = feriadosCache[ano] || [];
    return feriados.find(f => f.date === dataStr);
}

// ====================== SIDEBAR MOBILE ======================
function toggleSidebar() {
    document.getElementById('sidebar').classList.toggle('open');
}
function closeSidebar() {
    document.getElementById('sidebar').classList.remove('open');
}
window.toggleSidebar = toggleSidebar;
window.closeSidebar = closeSidebar;

// ====================== BLOB PARA BASE64 ======================
function blobToBase64(blob) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onloadend = () => resolve(reader.result.split(',')[1]);
        reader.onerror = reject;
        reader.readAsDataURL(blob);
    });
}