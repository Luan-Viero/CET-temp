function calcularDisponibilidadeTecnico(tec) {
    if (!tec.ativo || !tec.pode_plantao || !tec.disponivel) return false;
    if (!tec.horario_inicio || !tec.horario_fim) return true;
    const agora = new Date();
    const horaAtual = agora.getHours() * 60 + agora.getMinutes();
    const [hi, mi] = tec.horario_inicio.split(':').map(Number);
    const [hf, mf] = tec.horario_fim.split(':').map(Number);
    let inicio = hi * 60 + mi, fim = hf * 60 + mf;
    if (fim < inicio) fim += 1440;
    return horaAtual >= inicio && horaAtual <= fim;
}

async function carregarTecnicos() {
    let html = `<thead><tr><th>Nome</th><th>Equipe</th><th>Horário</th><th>Disponível</th><th>Ações</th></tr></thead><tbody>`;
    tecnicos.forEach(tec => {
        const eq = equipes.find(e => e.id === tec.equipe_id);
        const disponivel = calcularDisponibilidadeTecnico(tec);
        html += `<tr>
            <td><strong>${tec.nome}</strong></td>
            <td>${eq ? `Equipe ${eq.numero}` : 'Sem equipe'}</td>
            <td>${tec.horario_inicio || '--'} — ${tec.horario_fim || '--'}</td>
            <td><span class="badge ${disponivel ? 'badge-success' : 'badge-danger'}">${disponivel ? 'Disponível' : 'Indisponível'}</span></td>
            <td><button onclick="editarTecnico(${tec.id})" class="btn btn-outline"><i class="fas fa-edit"></i></button> <button onclick="excluirTecnico(${tec.id})" class="btn btn-danger"><i class="fas fa-trash"></i></button></td>
        </tr>`;
    });
    html += `</tbody>`;
    document.getElementById('tabelaTecnicos').innerHTML = html;
}

let tecnicoEditandoId = null;
function abrirModalTecnico(id = null) {
    tecnicoEditandoId = id;
    document.getElementById('modalTecnicoTitle').textContent = id ? "Editar Técnico" : "Novo Técnico";
    if (id) {
        const tec = tecnicos.find(t => t.id === id);
        if (tec) {
            document.getElementById('tecnicoNome').value = tec.nome;
            document.getElementById('tecnicoEquipe').value = tec.equipe_id || '';
            document.getElementById('tecnicoHorarioInicio').value = tec.horario_inicio || "08:00";
            document.getElementById('tecnicoHorarioFim').value = tec.horario_fim || "18:00";
            document.getElementById('tecnicoPodePlantao').checked = tec.pode_plantao !== false;
        }
    } else {
        document.getElementById('tecnicoNome').value = '';
        document.getElementById('tecnicoEquipe').value = '';
        document.getElementById('tecnicoHorarioInicio').value = "08:00";
        document.getElementById('tecnicoHorarioFim').value = "18:00";
        document.getElementById('tecnicoPodePlantao').checked = true;
    }
    atualizarSelectEquipe('tecnicoEquipe');
    abrirModal('modalTecnico');
}
function atualizarSelectEquipe(selectId) {
    const sel = document.getElementById(selectId);
    if (!sel) return;
    sel.innerHTML = '<option value="">Selecione...</option>';
    equipes.forEach(e => { if (e.ativo) sel.innerHTML += `<option value="${e.id}">Equipe ${e.numero}</option>`; });
}
async function salvarTecnico() {
    const nome = document.getElementById('tecnicoNome').value.trim();
    const equipe_id = document.getElementById('tecnicoEquipe').value ? parseInt(document.getElementById('tecnicoEquipe').value) : null;
    const horario_inicio = document.getElementById('tecnicoHorarioInicio').value;
    const horario_fim = document.getElementById('tecnicoHorarioFim').value;
    const pode_plantao = document.getElementById('tecnicoPodePlantao').checked;
    if (!nome) return toast("Nome obrigatório!", "danger");
    try {
        if (tecnicoEditandoId) await fetchAPI(`/tecnicos/${tecnicoEditandoId}`, 'PUT', { nome, equipe_id, horario_inicio, horario_fim, pode_plantao });
        else await fetchAPI('/tecnicos', 'POST', { nome, equipe_id, horario_inicio, horario_fim, pode_plantao });
        fecharModal('modalTecnico');
        await atualizarDadosGerais();
        carregarTecnicos();
        toast("Técnico salvo!", "success");
    } catch(e) { toast("Erro ao salvar técnico", "danger"); }
}
async function excluirTecnico(id) {
    if (confirm("Desativar este técnico?")) {
        await fetchAPI(`/tecnicos/${id}`, 'DELETE');
        await atualizarDadosGerais();
        carregarTecnicos();
        toast("Técnico desativado", "success");
    }
}
window.carregarTecnicos = carregarTecnicos;
window.abrirModalTecnico = abrirModalTecnico;
window.salvarTecnico = salvarTecnico;
window.editarTecnico = (id) => abrirModalTecnico(id);
window.excluirTecnico = excluirTecnico;