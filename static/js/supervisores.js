async function carregarSupervisores() {
    let html = `<thead><tr><th>Nome</th><th>Status</th><th>Disponível Hoje</th><th>Ações</th></tr></thead><tbody>`;
    if (supervisores.length === 0) html += `<tr><td colspan="4" style="text-align:center; padding:40px;">Nenhum supervisor cadastrado.</td></tr>`;
    else {
        supervisores.forEach(sup => {
            html += `<tr>
                <td><strong>${sup.nome}</strong></td>
                <td><span class="badge ${sup.ativo ? 'badge-success' : 'badge-danger'}">${sup.ativo ? 'Ativo' : 'Inativo'}</span></td>
                <td><span class="badge ${sup.disponivel ? 'badge-success' : 'badge-danger'}">${sup.disponivel ? 'Disponível' : 'Indisponível'}</span></td>
                <td><button onclick="editarSupervisor(${sup.id})" class="btn btn-outline"><i class="fas fa-edit"></i></button> <button onclick="desativarSupervisor(${sup.id})" class="btn btn-danger"><i class="fas fa-trash"></i></button></td>
            </tr>`;
        });
    }
    html += `</tbody>`;
    document.getElementById('tabelaSupervisores').innerHTML = html;
}

let supervisorEditandoId = null;
function abrirModalSupervisor(id = null) {
    supervisorEditandoId = id;
    document.getElementById('modalSupervisorTitle').textContent = id ? "Editar Supervisor" : "Novo Supervisor";
    document.getElementById('supervisorNome').value = id ? (supervisores.find(s => s.id === id)?.nome || '') : '';
    abrirModal('modalSupervisor');
}
async function salvarSupervisor() {
    const nome = document.getElementById('supervisorNome').value.trim();
    if (!nome) return toast("Nome obrigatório!", "danger");
    try {
        if (supervisorEditandoId) await fetchAPI(`/supervisores/${supervisorEditandoId}`, 'PUT', { nome });
        else await fetchAPI('/supervisores', 'POST', { nome });
        fecharModal('modalSupervisor');
        await atualizarDadosGerais();
        carregarSupervisores();
        toast("Supervisor salvo com sucesso!", "success");
    } catch(e) { toast("Erro ao salvar supervisor", "danger"); }
}
async function desativarSupervisor(id) {
    const sup = supervisores.find(s => s.id === id);
    if (!sup) return;
    if (confirm(`Desativar supervisor "${sup.nome}"?`)) {
        await fetchAPI(`/supervisores/${id}`, 'DELETE');
        await atualizarDadosGerais();
        carregarSupervisores();
        toast("Supervisor desativado", "success");
    }
}
window.carregarSupervisores = carregarSupervisores;
window.abrirModalSupervisor = abrirModalSupervisor;
window.salvarSupervisor = salvarSupervisor;
window.editarSupervisor = (id) => abrirModalSupervisor(id);
window.desativarSupervisor = desativarSupervisor;