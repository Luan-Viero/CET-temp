// ====================== NAVEGAÇÃO ======================
function navegar(sec) {
    document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('.sidebar-nav a').forEach(a => a.classList.remove('active'));
    
    const el = document.getElementById('section-'+sec);
    if (el) el.classList.add('active');
    
    const link = document.querySelector(`[data-section="${sec}"]`);
    if (link) link.classList.add('active');

    // Carregamentos específicos
    if (sec === 'dashboard') { 
        carregarDashboard(); 
        iniciarAtualizacaoTempoReal(); 
    } else { 
        pararAtualizacaoTempoReal(); 
    }
    
    if (sec === 'calendario') iniciarCalendario();
    if (sec === 'cronograma') { carregarAusencias(); renderCronograma(); }
    if (sec === 'trocas') carregarTrocas();
    if (sec === 'supervisores') carregarSupervisores();
    if (sec === 'equipes') carregarEquipes();
    if (sec === 'tecnicos') carregarTecnicos();

    // === MELHORIA NA SEÇÃO ESCALAS ===
    if (sec === 'escalas') {
        // Por padrão abre na aba de Técnicos
        if (!tabEscalasAtiva || tabEscalasAtiva === 'tecnicos') {
            ativarTabEscalas('tecnicos');
        } else {
            ativarTabEscalas('supervisores');
        }
    }
}

window.navegar = navegar;

async function carregarTrocas() {
    try {
        trocas = await fetchAPI('/solicitacoes');
        const t = document.getElementById('tabelaTrocas');
        if (!t) return;
        t.innerHTML = '<thead><tr><th>Plantão</th><th>Origem</th><th>Destino</th><th>Status</th><th>Ações</th></tr></thead><tbody>';
        trocas.forEach(s => {
            const p = plantoes.find(x => x.id === s.plantao_id);
            const o = tecnicos.find(x => x.id === s.tecnico_origem_id);
            const d = tecnicos.find(x => x.id === s.tecnico_destino_id);
            t.innerHTML += `<tr><td>${p ? p.data : ''}</td><td>${o ? o.nome : '?'}</td><td>${d ? d.nome : '?'}</td><td><span class="badge ${s.status === 'aprovado' ? 'badge-success' : s.status === 'rejeitado' ? 'badge-danger' : 'badge-warning'}">${s.status}</span></td><td>${s.status === 'pendente' ? `<button onclick="aprovarTroca(${s.id})">Aprovar</button> <button onclick="rejeitarTroca(${s.id})">Rejeitar</button>` : ''}</td></tr>`;
        });
        t.innerHTML += `</tbody>`;
    } catch(e) { console.error(e); }
}
window.carregarTrocas = carregarTrocas;

window.onload = async function() {
    await atualizarDadosGerais();
    const cronoMes = document.getElementById('cronoMes');
    if (cronoMes) cronoMes.value = new Date().toISOString().slice(0,7);
    inicializarSeletorEscalas();
    await carregarFeriados(new Date().getFullYear());
    carregarDashboard();
    iniciarAtualizacaoTempoReal();
    await iniciarCalendario();
    atualizarSecaoAtual();
    toast('Sistema carregado com sucesso!', 'success');
};

// ====================== ATUALIZAR SEÇÃO ATUAL ======================
function atualizarSecaoAtual() {
    const secoes = ['dashboard', 'supervisores', 'equipes', 'tecnicos', 'escalas', 'calendario', 'cronograma', 'trocas'];
    let secaoAtiva = null;
    
    for (let sec of secoes) {
        const el = document.getElementById('section-' + sec);
        if (el && el.classList.contains('active')) { 
            secaoAtiva = sec; 
            break; 
        }
    }
    if (!secaoAtiva) return;

    switch(secaoAtiva) {
        case 'dashboard': carregarDashboard(); break;
        case 'supervisores': carregarSupervisores(); break;
        case 'equipes': carregarEquipes(); break;
        case 'tecnicos': carregarTecnicos(); break;
        case 'escalas': 
            // Aqui está a parte importante:
            if (tabEscalasAtiva === 'supervisores') {
                carregarPlantoesSupervisores(1);   // ← Passando página 1
            } else {
                carregarPlantoesTecnicos(1);
            }
            break;
        case 'calendario': 
            if (window.calendar) iniciarCalendario(); 
            break;
        case 'cronograma': 
            carregarAusencias(); 
            renderCronograma(); 
            break;
        case 'trocas': 
            carregarTrocas(); 
            break;
    }
}

window.atualizarSecaoAtual = atualizarSecaoAtual;

