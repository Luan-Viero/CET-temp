async function carregarEquipes() {
    let html = `<thead><tr><th>Número</th><th>Disponível Agora</th><th>Técnicos</th><th>Ações</th></tr></thead><tbody>`;
    for (const eq of equipes) {
        const tecEquipe = tecnicos.filter(t => t.equipe_id === eq.id);
        const disp = tecEquipe.filter(t => calcularDisponibilidadeTecnico(t)).length;
        html += `<tr>
            <td><strong>Equipe ${eq.numero}</strong></td>
            <td><span class="badge ${disp > 0 ? 'badge-success' : 'badge-danger'}">${disp}/${tecEquipe.length} Disponíveis</span></td>
            <td>${tecEquipe.length} técnico(s)</td>
            <td><button onclick="editarEquipe(${eq.id})" class="btn btn-outline"><i class="fas fa-edit"></i></button> <button onclick="desativarEquipe(${eq.id})" class="btn btn-danger"><i class="fas fa-trash"></i></button></td>
        </tr>`;
    }
    html += `</tbody>`;
    document.getElementById('tabelaEquipes').innerHTML = html;
}

let equipeEditandoId = null;
function abrirModalEquipe(id = null) {
    equipeEditandoId = id;
    document.getElementById('modalEquipeTitle').textContent = id ? "Editar Equipe" : "Nova Equipe";
    if (id) document.getElementById('equipeNumero').value = equipes.find(e => e.id === id)?.numero || '';
    else document.getElementById('equipeNumero').value = '';
    carregarTecnicosNoModal();
    abrirModal('modalEquipe');
}

function carregarTecnicosNoModal() {
    const container = document.getElementById('tecnicosCheckboxContainer');
    if (!container) return;
    let html = '';
    tecnicos.forEach(tec => {
        if (tec.ativo) {
            // CORREÇÃO: Verifica se o técnico já pertence à equipe em edição para marcar o checkbox
            const isChecked = (equipeEditandoId && tec.equipe_id == equipeEditandoId) ? 'checked' : '';
            
            html += `<div class="checkbox-item">
                <input type="checkbox" id="tec_${tec.id}" value="${tec.id}" ${isChecked}> 
                <label for="tec_${tec.id}">${tec.nome}</label>
            </div>`;
        }
    });
    container.innerHTML = html || '<p style="color:#64748b;">Nenhum técnico ativo cadastrado.</p>';
}

async function salvarEquipe() {
    const numero = parseInt(document.getElementById('equipeNumero').value);
    if (!numero) return toast("Número da equipe obrigatório!", "danger");
    try {
        if (equipeEditandoId) await fetchAPI(`/equipes/${equipeEditandoId}`, 'PUT', { numero });
        else { const nova = await fetchAPI('/equipes', 'POST', { numero }); equipeEditandoId = nova.id; }
        
        const tecSelecionados = Array.from(document.querySelectorAll('#tecnicosCheckboxContainer input:checked')).map(cb => parseInt(cb.value));
        
        // AJUSTE: Removido o 'tecSelecionados.length &&' para permitir salvar alterações mesmo se você quiser remover TODOS os técnicos da equipe
        if (equipeEditandoId) {
            await fetchAPI(`/equipes/${equipeEditandoId}`, 'PUT', { numero, tecnicos_ids: tecSelecionados });
        }
        
        fecharModal('modalEquipe');
        await atualizarDadosGerais();
        carregarEquipes();
        toast("Equipe salva!", "success");
    } catch(e) { toast("Erro ao salvar equipe", "danger"); }
}

async function desativarEquipe(id) {
    const eq = equipes.find(e => e.id === id);
    if (!eq) return;
    if (tecnicos.some(t => t.equipe_id === id)) return toast("Exclua os técnicos da equipe primeiro!", "warning");
    if (confirm(`Desativar Equipe ${eq.numero}?`)) {
        await fetchAPI(`/equipes/${id}`, 'DELETE');
        await atualizarDadosGerais();
        carregarEquipes();
        toast("Equipe desativada", "success");
    }
}

window.carregarEquipes = carregarEquipes;
window.abrirModalEquipe = abrirModalEquipe;
window.salvarEquipe = salvarEquipe;
window.editarEquipe = (id) => abrirModalEquipe(id);
window.desativarEquipe = desativarEquipe;