// ====================== CONTROLE DE MODAIS ======================
function abrirModal(id) {
  const modalOverlay = document.getElementById(id);
  if (modalOverlay) {
    modalOverlay.classList.add("active");
    modalOverlay.style.display = "flex";
    document.body.style.overflow = "hidden";
  } else {
    console.error(`Modal "${id}" não encontrado.`);
  }
}

function fecharModal(id) {
  const modalOverlay = document.getElementById(id);
  if (modalOverlay) {
    modalOverlay.classList.remove("active");
    setTimeout(() => {
      if (!modalOverlay.classList.contains("active")) {
        modalOverlay.style.display = "none";
        document.body.style.overflow = "";
      }
    }, 250);
  }
}

window.fecharModal = fecharModal;
window.abrirModal = abrirModal;

// ====================== MODAL SUPERVISOR ======================
window.abrirModalSupervisor = function (Id = null) {
  document.getElementById("modalSupervisorTitle").innerText = Id
    ? "Editar Supervisor"
    : "Novo Supervisor";
  document.getElementById("supervisorId")?.setAttribute("value", Id || "");
  document.getElementById("supervisorNome").value = "";
  if (Id) {
    const sup = supervisores.find((s) => s.id == Id);
    if (sup) document.getElementById("supervisorNome").value = sup.nome;
  }
  abrirModal("modalSupervisor");
};

window.salvarSupervisor = async function () {
  const id = document.getElementById("supervisorId")?.value;
  const nome = document.getElementById("supervisorNome").value.trim();
  if (!nome) return toast("Informe o nome do supervisor", "warning");

  const payload = { nome, ativo: true };
  const method = id ? "PUT" : "POST";
  const url = id ? `/supervisores/${id}` : "/supervisores";

  try {
    await fetchAPI(url, method, payload);
    toast(`Supervisor ${id ? "atualizado" : "criado"} com sucesso!`, "success");
    fecharModal("modalSupervisor");
    await atualizarDadosGerais();
    if (typeof carregarSupervisores === "function") carregarSupervisores();
  } catch (err) {
    toast(err.message, "danger");
  }
};

// ====================== MODAL EQUIPE ======================
window.abrirModalEquipe = async function (id = null) {
  console.log("🔧 Abrindo modal de equipe - ID:", id);

  document.getElementById("modalEquipeTitle").innerText = id
    ? "Editar Equipe"
    : "Nova Equipe";

  document.getElementById("equipeId").value = id || "";
  document.getElementById("equipeNumero").value = "";

  const container = document.getElementById("tecnicosCheckboxContainer");
  if (!container) {
    console.error("Container de técnicos não encontrado!");
    return;
  }

  container.innerHTML = "<p>Carregando...</p>";
  let tecnicosDaEquipe = [];

  // === TENTA BUSCAR DO SERVIDOR SE FOR EDIÇÃO ===
  if (id) {
    try {
      console.log(`Buscando dados da equipe ${id} no servidor...`);
      const equipe = await fetchAPI(`/equipes/${id}`);
      console.log("✅ Equipe recebida do servidor:", equipe);

      document.getElementById("equipeNumero").value = equipe.numero || "";

      if (equipe.tecnicos_ids) {
        tecnicosDaEquipe = equipe.tecnicos_ids.map(id => Number(id));
        console.log("Técnicos da equipe (do servidor):", tecnicosDaEquipe);
      }
    } catch (err) {
      console.error("❌ Erro ao buscar equipe do servidor:", err);
      const equipeGlobal = equipes.find(e => e.id == id);
      if (equipeGlobal && equipeGlobal.tecnicos_ids) {
        tecnicosDaEquipe = equipeGlobal.tecnicos_ids.map(id => Number(id));
      }
    }
  }

  // Monta os checkboxes
  container.innerHTML = "";

  const tecnicosAtivos = tecnicos
    .filter(t => t.ativo)
    .sort((a, b) => a.nome.localeCompare(b.nome));

  if (tecnicosAtivos.length === 0) {
    container.innerHTML = "<p style='color:red; padding:15px;'>Nenhum técnico ativo.</p>";
    return;
  }

  tecnicosAtivos.forEach(tec => {
    const tecIdNum = Number(tec.id);
    const isChecked = tecnicosDaEquipe.includes(tecIdNum);

    const div = document.createElement("div");
    div.className = "checkbox-item";
    div.innerHTML = `
      <input 
        type="checkbox" 
        id="tec_eq_${tec.id}" 
        value="${tec.id}" 
        ${isChecked ? "checked" : ""}
      >
      <label for="tec_eq_${tec.id}">${tec.nome}</label>
    `;
    container.appendChild(div);
  });

  console.log("Modal de equipe montado.");
  
  // ======= ADICIONE ESTA LINHA AQUI NO FINAL =======
  abrirModal("modalEquipe"); 
};

window.salvarEquipe = async function () {
  const id = document.getElementById("equipeId")?.value;
  const numero = document.getElementById("equipeNumero").value.trim();
  if (!numero) return toast("Informe o número da equipe", "warning");

  const tecnicosIds = Array.from(
    document.querySelectorAll("#tecnicosCheckboxContainer input:checked"),
  ).map((cb) => parseInt(cb.value));

  const payload = {
    numero: parseInt(numero),
    ativo: true,
    tecnicos_ids: tecnicosIds,
  };
  const method = id ? "PUT" : "POST";
  const url = id ? `/equipes/${id}` : "/equipes";

  try {
    await fetchAPI(url, method, payload);
    toast(`Equipe ${id ? "atualizada" : "criada"} com sucesso!`, "success");
    fecharModal("modalEquipe");
    await atualizarDadosGerais();
    if (typeof carregarEquipes === "function") carregarEquipes();
  } catch (err) {
    toast(err.message, "danger");
  }
};

// ====================== MODAL TÉCNICO ======================
window.abrirModalTecnico = function (id = null) {
  document.getElementById("modalTecnicoTitle").innerText = id
    ? "Editar Técnico"
    : "Novo Técnico";
  document.getElementById("tecnicoId")?.setAttribute("value", id || "");
  document.getElementById("tecnicoNome").value = "";
  document.getElementById("tecnicoEquipe").innerHTML =
    '<option value="">Selecione a equipe</option>';
  document.getElementById("tecnicoHorarioInicio").value = "";
  document.getElementById("tecnicoHorarioFim").value = "";
  document.getElementById("tecnicoPodePlantao").checked = true;

  equipes
    .filter((e) => e.ativo)
    .forEach((eq) => {
      const option = document.createElement("option");
      option.value = eq.id;
      option.textContent = `Equipe ${eq.numero}`;
      document.getElementById("tecnicoEquipe").appendChild(option);
    });

  if (id) {
    const tec = tecnicos.find((t) => t.id == id);
    if (tec) {
      document.getElementById("tecnicoNome").value = tec.nome;
      if (tec.equipe_id)
        document.getElementById("tecnicoEquipe").value = tec.equipe_id;
      document.getElementById("tecnicoHorarioInicio").value =
        tec.horario_inicio || "";
      document.getElementById("tecnicoHorarioFim").value =
        tec.horario_fim || "";
      document.getElementById("tecnicoPodePlantao").checked = tec.pode_plantao;
    }
  }
  abrirModal("modalTecnico");
};

window.salvarTecnico = async function () {
  const id = document.getElementById("tecnicoId")?.value;
  const nome = document.getElementById("tecnicoNome").value.trim();
  const equipeId = document.getElementById("tecnicoEquipe").value;
  const horarioInicio = document.getElementById("tecnicoHorarioInicio").value;
  const horarioFim = document.getElementById("tecnicoHorarioFim").value;
  const podePlantao = document.getElementById("tecnicoPodePlantao").checked;

  if (!nome) return toast("Informe o nome do técnico", "warning");

  const payload = {
    nome,
    equipe_id: equipeId ? parseInt(equipeId) : null,
    horario_inicio: horarioInicio || null,
    horario_fim: horarioFim || null,
    pode_plantao: podePlantao,
    ativo: true,
  };
  const method = id ? "PUT" : "POST";
  const url = id ? `/tecnicos/${id}` : "/tecnicos";

  try {
    await fetchAPI(url, method, payload);
    toast(`Técnico ${id ? "atualizado" : "criado"} com sucesso!`, "success");
    fecharModal("modalTecnico");
    await atualizarDadosGerais();
    if (typeof carregarTecnicos === "function") carregarTecnicos();
  } catch (err) {
    toast(err.message, "danger");
  }
};

// ====================== MODAL PLANTÃO ======================
function popularEquipesNoModalPlantao() {
  const selectEquipe = document.getElementById("plantaoEquipe");
  if (!selectEquipe) return;
  const valorAtual = selectEquipe.value;
  selectEquipe.innerHTML = '<option value="">Selecione a equipe</option>';
  const equipesAtivas = equipes.filter((e) => e.ativo);
  equipesAtivas.sort((a, b) => a.numero - b.numero);
  equipesAtivas.forEach((eq) => {
    const option = document.createElement("option");
    option.value = eq.id;
    option.textContent = `Equipe ${eq.numero}`;
    selectEquipe.appendChild(option);
  });
  if (valorAtual && equipesAtivas.some((e) => e.id == valorAtual)) {
    selectEquipe.value = valorAtual;
  }
}

function popularSupervisoresNoModalPlantao() {
  const selectSup = document.getElementById("plantaoSupervisorId");
  if (!selectSup) return;
  const valorAtual = selectSup.value;
  selectSup.innerHTML = '<option value="">Selecione o supervisor</option>';
  supervisores
    .filter((s) => s.ativo)
    .sort((a, b) => a.nome.localeCompare(b.nome))
    .forEach((sup) => {
      const option = document.createElement("option");
      option.value = sup.id;
      option.textContent = sup.nome;
      selectSup.appendChild(option);
    });
  if (valorAtual && supervisores.some((s) => s.id == valorAtual)) {
    selectSup.value = valorAtual;
  }
}

function carregarTecnicosNoModalPlantao(tecnicosSelecionados = []) {
  const container = document.getElementById("tecnicosPlantaoContainer");
  if (!container) return;
  const tecnicosDisponiveis = tecnicos.filter((t) => t.ativo && t.pode_plantao);
  if (tecnicosDisponiveis.length === 0) {
    container.innerHTML =
      '<div class="alert alert-warning">Nenhum técnico disponível para plantão.</div>';
    return;
  }
  tecnicosDisponiveis.sort((a, b) => a.nome.localeCompare(b.nome));
  let html = "";
  for (const tec of tecnicosDisponiveis) {
    const equipeInfo = tec.equipe_id
      ? ` (Eq ${getEquipeNumero(tec.equipe_id)})`
      : "";
    const checked = tecnicosSelecionados.includes(tec.id) ? "checked" : "";
    html += `
            <label class="checkbox-item" style="display: flex; align-items: center; gap: 6px; padding: 6px; border-radius: 8px;">
                <input type="checkbox" class="tecnico-plantao-checkbox" value="${tec.id}" ${checked}>
                <strong>${tec.nome}</strong>${equipeInfo}
            </label>
        `;
  }
  container.innerHTML = html;
  const checkboxes = document.querySelectorAll(
    "#tecnicosPlantaoContainer .tecnico-plantao-checkbox",
  );
  const atualizarContador = () => {
    const selecionados = document.querySelectorAll(
      "#tecnicosPlantaoContainer .tecnico-plantao-checkbox:checked",
    ).length;
    const countSpan = document.getElementById("tecnicosCount");
    if (countSpan) countSpan.innerText = `(${selecionados}/2)`;
    checkboxes.forEach((cb) => {
      cb.disabled = !cb.checked && selecionados >= 2;
    });
  };
  checkboxes.forEach((cb) => cb.addEventListener("change", atualizarContador));
  atualizarContador();
}

function toggleCamposPorTipo() {
  const tipo = document.getElementById("plantaoTipo").value;
  const camposTecnico = document.getElementById("camposTecnico");
  const camposSupervisor = document.getElementById("camposSupervisor");
  if (tipo === "Supervisor") {
    camposTecnico.style.display = "none";
    camposSupervisor.style.display = "block";
    popularSupervisoresNoModalPlantao();
  } else {
    camposTecnico.style.display = "block";
    camposSupervisor.style.display = "none";
    popularEquipesNoModalPlantao();
  }
}

window.abrirModalPlantao = function (plantaoId = null) {
  document.getElementById("plantaoId").value = "";
  document.getElementById("plantaoData").value = "";
  document.getElementById("plantaoEquipe").innerHTML =
    '<option value="">Selecione a equipe</option>';
  document.getElementById("plantaoObs").value = "";
  document.getElementById("plantaoSupervisorInicio").value = "";
  document.getElementById("plantaoSupervisorFim").value = "";
  document.getElementById("plantaoSupervisorId").innerHTML =
    '<option value="">Selecione o supervisor</option>';
  document.getElementById("plantaoTipo").value = "P1";
  toggleCamposPorTipo();
  carregarTecnicosNoModalPlantao([]);
  if (plantaoId) carregarPlantaoParaEdicao(plantaoId);
  abrirModal("modalPlantao");
};

async function carregarPlantaoParaEdicao(plantaoId) {
  try {
    const data = await fetchAPI(`/plantoes/${plantaoId}`);
    document.getElementById("plantaoId").value = plantaoId;
    if (data.tipo === "Supervisor") {
      document.getElementById("plantaoTipo").value = "Supervisor";
      toggleCamposPorTipo();
      document.getElementById("plantaoSupervisorInicio").value =
        data.data_inicio;
      document.getElementById("plantaoSupervisorFim").value = data.data_fim;
      if (data.supervisor_id)
        document.getElementById("plantaoSupervisorId").value =
          data.supervisor_id;
    } else {
      document.getElementById("plantaoTipo").value = data.tipo;
      toggleCamposPorTipo();
      document.getElementById("plantaoData").value = data.data;
      if (data.equipe_id)
        document.getElementById("plantaoEquipe").value = data.equipe_id;
      document.getElementById("plantaoObs").value = data.observacao || "";
      carregarTecnicosNoModalPlantao(data.tecnicos_ids || []);
    }
  } catch (err) {
    toast("Erro ao carregar plantão para edição", "danger");
  }
}

window.salvarPlantao = async function () {
  const tipo = document.getElementById("plantaoTipo").value;
  const plantaoId = document.getElementById("plantaoId").value;
  let url = "/plantoes";
  let method = "POST";
  if (plantaoId) {
    url = `/plantoes/${plantaoId}`;
    method = "PUT";
  }
  let payload = { tipo };
  if (tipo === "Supervisor") {
    const dataInicio = document.getElementById("plantaoSupervisorInicio").value;
    const dataFim = document.getElementById("plantaoSupervisorFim").value;
    const supervisorId = document.getElementById("plantaoSupervisorId").value;
    if (!dataInicio || !dataFim || !supervisorId) {
      toast("Preencha todas as informações do supervisor", "warning");
      return;
    }
    payload.data_inicio = dataInicio;
    payload.data_fim = dataFim;
    payload.supervisor_id = parseInt(supervisorId);
  } else {
    const dataPlantao = document.getElementById("plantaoData").value;
    const equipeId = document.getElementById("plantaoEquipe").value;
    if (!dataPlantao) return toast("Selecione a data do plantão", "warning");
    if (!equipeId) return toast("Selecione a equipe do plantão", "warning");
    payload.data = dataPlantao;
    payload.equipe_id = parseInt(equipeId);
    payload.observacao = document.getElementById("plantaoObs").value || "";
    const tecnicosSelecionados = Array.from(
      document.querySelectorAll(
        "#tecnicosPlantaoContainer .tecnico-plantao-checkbox:checked",
      ),
    ).map((cb) => parseInt(cb.value));
    if (tecnicosSelecionados.length === 0)
      return toast("Selecione pelo menos um técnico", "warning");
    if (tecnicosSelecionados.length > 2)
      return toast("Máximo de 2 técnicos por plantão", "warning");
    payload.tecnicos_ids = tecnicosSelecionados;
  }
  try {
    await fetchAPI(url, method, payload);
    toast("Plantão salvo com sucesso!", "success");
    fecharModal("modalPlantao");
    if (typeof tabEscalasAtiva !== "undefined") {
      if (tabEscalasAtiva === "tecnicos") carregarPlantoesTecnicos(1);
      else carregarPlantoesSupervisores(1);
    }
    if (typeof renderCronograma === "function") renderCronograma();
  } catch (err) {
    toast(err.message || "Erro ao salvar plantão", "danger");
  }
};

// ====================== MODAL AUSÊNCIA ======================
function popularSelectAusencia() {
  const selectTec = document.getElementById("ausenciaTecnico");
  if (selectTec) {
    selectTec.innerHTML = '<option value="">Selecione o Técnico...</option>';
    tecnicos
      .filter((t) => t.ativo)
      .forEach((tec) => {
        const option = document.createElement("option");
        option.value = tec.id;
        option.textContent = `${tec.nome} ${tec.equipe_id ? `(Eq ${getEquipeNumero(tec.equipe_id)})` : ""}`;
        selectTec.appendChild(option);
      });
  }
  const selectSup = document.getElementById("ausenciaSupervisor");
  if (selectSup) {
    selectSup.innerHTML = '<option value="">Selecione o Supervisor...</option>';
    supervisores
      .filter((s) => s.ativo)
      .forEach((sup) => {
        const option = document.createElement("option");
        option.value = sup.id;
        option.textContent = sup.nome;
        selectSup.appendChild(option);
      });
  }
}

window.atualizarTipoAusencia = function () {
  const tipo = document.getElementById("ausenciaTipoPessoa").value;
  const grupoTec = document.getElementById("grupoTecnicoAusencia");
  const grupoSup = document.getElementById("grupoSupervisorAusencia");
  if (tipo === "tecnico") {
    grupoTec.style.display = "block";
    grupoSup.style.display = "none";
    document.getElementById("ausenciaSupervisor").required = false;
    document.getElementById("ausenciaTecnico").required = true;
  } else {
    grupoTec.style.display = "none";
    grupoSup.style.display = "block";
    document.getElementById("ausenciaTecnico").required = false;
    document.getElementById("ausenciaSupervisor").required = true;
  }
};

window.abrirModalAusencia = function () {
  popularSelectAusencia();
  window.atualizarTipoAusencia();
  const hoje = new Date().toISOString().split("T")[0];
  document.getElementById("ausenciaInicio").value = hoje;
  document.getElementById("ausenciaFim").value = hoje;
  document.getElementById("ausenciaMotivo").value = "";
  abrirModal("modalAusencia");
};

window.salvarAusencia = async function () {
  const tipoPessoa = document.getElementById("ausenciaTipoPessoa").value;
  let payload = {
    tipo: document.getElementById("ausenciaTipo").value,
    inicio: document.getElementById("ausenciaInicio").value,
    fim: document.getElementById("ausenciaFim").value,
    motivo: document.getElementById("ausenciaMotivo").value || null,
  };
  if (tipoPessoa === "tecnico") {
    const tecnicoId = document.getElementById("ausenciaTecnico").value;
    if (!tecnicoId) return toast("Selecione o técnico", "warning");
    payload.tecnico_id = parseInt(tecnicoId);
  } else {
    const supervisorId = document.getElementById("ausenciaSupervisor").value;
    if (!supervisorId) return toast("Selecione o supervisor", "warning");
    payload.supervisor_id = parseInt(supervisorId);
  }
  try {
    await fetchAPI("/ausencias", "POST", payload);
    toast("Ausência registrada com sucesso!", "success");
    fecharModal("modalAusencia");
    await atualizarDadosGerais();
    if (typeof renderCronograma === "function") renderCronograma();
  } catch (err) {
    toast(err.message, "danger");
  }
};

// ====================== MODAL RELATÓRIOS ======================
async function abrirModalRelatorios() {
  abrirModal("modalRelatorios");
  setTimeout(() => {
    popularListaTecnicos();
    popularListaSupervisores();
    const mesAtual = new Date().toISOString().slice(0, 7);
    document.getElementById("relatorioMesGeral").value = mesAtual;
    document.getElementById("relatorioMesTecnicos").value = mesAtual;
    document.getElementById("relatorioMesSupervisores").value = mesAtual;
  }, 100);
}
window.abrirModalRelatorios = abrirModalRelatorios;

function ativarTabRelatorio(tab) {
  document
    .querySelectorAll(".tab-relatorio-content")
    .forEach((div) => (div.style.display = "none"));
  document.getElementById(`tab-${tab}`).style.display = "block";
  document
    .querySelectorAll(".tab-relatorio-btn")
    .forEach((btn) => btn.classList.remove("active"));
  document
    .querySelector(`.tab-relatorio-btn[data-tab="${tab}"]`)
    .classList.add("active");
}
window.ativarTabRelatorio = ativarTabRelatorio;

function popularListaTecnicos() {
  const container = document.getElementById("listaTecnicosCheckbox");
  if (!container) return;
  container.innerHTML = "";
  tecnicos
    .filter((t) => t.ativo)
    .sort((a, b) => a.nome.localeCompare(b.nome))
    .forEach((tec) => {
      const eq = equipes.find((e) => e.id === tec.equipe_id);
      const equipeTxt = eq
        ? `<small style="color:#64748b;"> (Eq ${eq.numero})</small>`
        : "";
      const div = document.createElement("div");
      div.className = "checkbox-item";
      div.innerHTML = `<input type="checkbox" id="tec_${tec.id}" value="${tec.id}"><label for="tec_${tec.id}">${tec.nome}${equipeTxt}</label>`;
      container.appendChild(div);
    });
}

function popularListaSupervisores() {
  const container = document.getElementById("listaSupervisoresCheckbox");
  if (!container) return;
  container.innerHTML = "";
  supervisores
    .filter((s) => s.ativo)
    .sort((a, b) => a.nome.localeCompare(b.nome))
    .forEach((sup) => {
      const div = document.createElement("div");
      div.className = "checkbox-item";
      div.innerHTML = `<input type="checkbox" id="sup_${sup.id}" value="${sup.id}"><label for="sup_${sup.id}">${sup.nome}</label>`;
      container.appendChild(div);
    });
}

// ====================== GERAÇÃO DE HTML DOS RELATÓRIOS ======================
async function gerarRelatorioGeralHTML(mes) {
  const [anoRef, mesRef] = mes.split("-").map(Number);
  const mesAnterior = mesRef === 1 ? 12 : mesRef - 1;
  const anoAnterior = mesRef === 1 ? anoRef - 1 : anoRef;
  const inicio = new Date(anoAnterior, mesAnterior - 1, 21);
  const fim = new Date(anoRef, mesRef - 1, 20);

  const datas = [];
  const diaAtual = new Date(inicio);
  while (diaAtual <= fim) {
    datas.push(new Date(diaAtual));
    diaAtual.setDate(diaAtual.getDate() + 1);
  }

  const primeiroDia = inicio.toISOString().slice(0, 10);
  const ultimoDia = fim.toISOString().slice(0, 10);

  const response = await fetchAPI(
    `/plantoes?start_date=${primeiroDia}&end_date=${ultimoDia}&per_page=100`,
  );
  const plantoesMes = Array.isArray(response)
    ? response
    : response && response.itens
      ? response.itens
      : [];

  const ausenciasMes = ausencias.filter(
    (a) => a.inicio <= ultimoDia && a.fim >= primeiroDia,
  );
  const pessoas = [];
  tecnicos
    .filter((t) => t.ativo)
    .forEach((t) =>
      pessoas.push({
        id: t.id,
        nome: t.nome,
        tipo: "tecnico",
        equipe: t.equipe_id ? getEquipeNumero(t.equipe_id) : "",
      }),
    );
  supervisores
    .filter((s) => s.ativo)
    .forEach((s) =>
      pessoas.push({ id: s.id, nome: s.nome, tipo: "supervisor", equipe: "" }),
    );
  let htmlCrono = `<h4>Cronograma de Plantões - ${mes.replace("-", "/")}</h4><table class="crono-table" style="width:100%; font-size:0.75rem;"><thead><tr><th>Nome</th>`;
  for (const d of datas) {
    const diaStr = d.getDate().toString().padStart(2, "0");
    const mesStr = (d.getMonth() + 1).toString().padStart(2, "0");
    htmlCrono += `<th>${diaStr}/${mesStr}</th>`;
  }
  htmlCrono += `</tr></thead><tbody>`;
  for (const pessoa of pessoas) {
    htmlCrono += `<tr><td style="font-weight:600;">${pessoa.nome}${pessoa.equipe ? `<br><small>Eq ${pessoa.equipe}</small>` : ""}</td>`;
    for (const d of datas) {
      const dataStr = d.toISOString().slice(0, 10);
      let texto = "",
        classe = "";
      if (pessoa.tipo === "tecnico") {
        const plantao = plantoesMes.find(
          (p) => p.data === dataStr && p.tecnicos_ids?.includes(pessoa.id),
        );
        if (plantao) {
          texto = plantao.tipo;
          classe = plantao.tipo;
        }
        const ausencia = ausenciasMes.find(
          (a) =>
            a.tecnico_id === pessoa.id &&
            dataStr >= a.inicio &&
            dataStr <= a.fim,
        );
        if (ausencia) {
          texto = ausencia.tipo === "ferias" ? "Férias" : "Folga";
          classe = texto;
        }
      } else {
        const plantaoSup = plantoesMes.find(
          (p) =>
            p.tipo === "Supervisor" &&
            p.supervisor_id === pessoa.id &&
            dataStr >= p.data_inicio &&
            dataStr <= p.data_fim,
        );
        if (plantaoSup) {
          texto = "Sup";
          classe = "supervisor";
        }
        const ausenciaSup = ausenciasMes.find(
          (a) =>
            a.supervisor_id === pessoa.id &&
            dataStr >= a.inicio &&
            dataStr <= a.fim,
        );
        if (ausenciaSup) {
          texto = ausenciaSup.tipo === "ferias" ? "F" : "F";
          classe = texto;
        }
      }
      htmlCrono += `<td style="text-align:center;"><div class="crono-cell ${classe}" style="padding:4px;">${texto}</div></td>`;
    }
    htmlCrono += `</tr>`;
  }
  htmlCrono += `</tbody></table>`;
  let htmlResumo = `<h4 style="margin-top:30px;">Resumo por Pessoa</h4><table class="crono-table" style="width:100%;"><thead><tr><th>Nome</th><th>Cargo</th><th>P1</th><th>P2</th><th>Sup</th><th>Dias Ausência</th><th>Motivos</th></tr></thead><tbody>`;
  for (const pessoa of pessoas) {
    let p1 = 0,
      p2 = 0,
      sup = 0,
      diasAusencia = 0;
    let motivos = new Set();
    for (const d of datas) {
      const dataStr = d.toISOString().slice(0, 10);
      if (pessoa.tipo === "tecnico") {
        const plantao = plantoesMes.find(
          (p) => p.data === dataStr && p.tecnicos_ids?.includes(pessoa.id),
        );
        if (plantao) {
          if (plantao.tipo === "P1") p1++;
          else if (plantao.tipo === "P2") p2++;
        }
        const ausencia = ausenciasMes.find(
          (a) =>
            a.tecnico_id === pessoa.id &&
            dataStr >= a.inicio &&
            dataStr <= a.fim,
        );
        if (ausencia) {
          diasAusencia++;
          motivos.add(`${ausencia.tipo} (${ausencia.motivo || "sem motivo"})`);
        }
      } else {
        const plantaoSup = plantoesMes.find(
          (p) =>
            p.tipo === "Supervisor" &&
            p.supervisor_id === pessoa.id &&
            dataStr >= p.data_inicio &&
            dataStr <= p.data_fim,
        );
        if (plantaoSup) sup++;
        const ausenciaSup = ausenciasMes.find(
          (a) =>
            a.supervisor_id === pessoa.id &&
            dataStr >= a.inicio &&
            dataStr <= a.fim,
        );
        if (ausenciaSup) {
          diasAusencia++;
          motivos.add(
            `${ausenciaSup.tipo} (${ausenciaSup.motivo || "sem motivo"})`,
          );
        }
      }
    }
    htmlResumo += `<tr><td>${pessoa.nome}</td><td>${pessoa.tipo === "tecnico" ? "Técnico" : "Supervisor"}</td><td>${p1}</td><td>${p2}</td><td>${sup}</td><td>${diasAusencia}</td><td>${Array.from(motivos).join(", ") || "-"}</td></tr>`;
  }
  htmlResumo += `</tbody></table>`;
  return `<div style="font-family:var(--font);">${htmlCrono}${htmlResumo}</div>`;
}

async function gerarRelatorioTecnicosHTML(mes, tecnicosIds) {
  const [anoRef, mesRef] = mes.split("-").map(Number);
  const mesAnterior = mesRef === 1 ? 12 : mesRef - 1;
  const anoAnterior = mesRef === 1 ? anoRef - 1 : anoRef;
  const inicio = new Date(anoAnterior, mesAnterior - 1, 21);
  const fim = new Date(anoRef, mesRef - 1, 20);
  const datas = [];
  const diaAtual = new Date(inicio);
  while (diaAtual <= fim) {
    datas.push(new Date(diaAtual));
    diaAtual.setDate(diaAtual.getDate() + 1);
  }

  const primeiroDia = inicio.toISOString().slice(0, 10);
  const ultimoDia = fim.toISOString().slice(0, 10);

  const response = await fetchAPI(
    `/plantoes?start_date=${primeiroDia}&end_date=${ultimoDia}&per_page=100`,
  );
  const todosPlantoesMes =
    (response && response.itens) || (Array.isArray(response) ? response : []);
  const plantoesMes = todosPlantoesMes.filter(
    (p) => p.tipo === "P1" || p.tipo === "P2",
  );

  const ausenciasMes = ausencias.filter(
    (a) => a.tecnico_id && a.inicio <= ultimoDia && a.fim >= primeiroDia,
  );
  let html = `<h4>Relatório Detalhado de Técnicos - ${mes.replace("-", "/")}</h4><table class="crono-table" style="width:100%;"><thead><tr><th>Data</th><th>Técnico</th><th>Equipe</th><th>Tipo</th><th>Motivo</th><th>Observação</th></tr></thead><tbody>`;
  for (const tecId of tecnicosIds) {
    const tecnico = tecnicos.find((t) => t.id === tecId);
    if (!tecnico) continue;
    const equipeNome = tecnico.equipe_id
      ? `Equipe ${getEquipeNumero(tecnico.equipe_id)}`
      : "-";
    for (const d of datas) {
      const dataStr = d.toISOString().slice(0, 10);
      let tipo = "",
        motivo = "",
        obs = "";
      const plantao = plantoesMes.find(
        (p) => p.data === dataStr && p.tecnicos_ids?.includes(tecId),
      );
      if (plantao) {
        tipo = plantao.tipo;
        motivo = "Escalado";
        obs = `Plantão ${plantao.tipo}`;
      }
      const ausencia = ausenciasMes.find(
        (a) =>
          a.tecnico_id === tecId && dataStr >= a.inicio && dataStr <= a.fim,
      );
      if (ausencia) {
        tipo = ausencia.tipo === "ferias" ? "Férias" : "Folga";
        motivo = ausencia.motivo || "Não informado";
        obs = `Período: ${ausencia.inicio} a ${ausencia.fim}`;
      }
      if (tipo)
        html += `<tr><td>${dataStr}</td><td>${tecnico.nome}</td><td>${equipeNome}</td><td>${tipo}</td><td>${motivo}</td><td>${obs}</td></tr>`;
    }
  }
  html += `</tbody></table>`;
  return html;
}

async function gerarRelatorioSupervisoresHTML(mes, supervisoresIds) {
  const [anoRef, mesRef] = mes.split("-").map(Number);
  const mesAnterior = mesRef === 1 ? 12 : mesRef - 1;
  const anoAnterior = mesRef === 1 ? anoRef - 1 : anoRef;
  const inicio = new Date(anoAnterior, mesAnterior - 1, 21);
  const fim = new Date(anoRef, mesRef - 1, 20);
  const datas = [];
  const diaAtual = new Date(inicio);
  while (diaAtual <= fim) {
    datas.push(new Date(diaAtual));
    diaAtual.setDate(diaAtual.getDate() + 1);
  }

  const primeiroDia = inicio.toISOString().slice(0, 10);
  const ultimoDia = fim.toISOString().slice(0, 10);

  const response = await fetchAPI(
    `/plantoes?start_date=${primeiroDia}&end_date=${ultimoDia}&per_page=100`,
  );
  const todosPlantoesMes = Array.isArray(response)
    ? response
    : response && response.itens
      ? response.itens
      : [];
  const plantoesSup = todosPlantoesMes.filter((p) => p.tipo === "Supervisor");

  const ausenciasSup = ausencias.filter(
    (a) => a.supervisor_id && a.inicio <= ultimoDia && a.fim >= primeiroDia,
  );
  let html = `<h4>Relatório de Supervisores - ${mes.replace("-", "/")}</h4><table class="crono-table" style="width:100%;"><thead><tr><th>Data</th><th>Supervisor</th><th>Tipo</th><th>Motivo</th></tr></thead><tbody>`;
  for (const supId of supervisoresIds) {
    const supervisor = supervisores.find((s) => s.id === supId);
    if (!supervisor) continue;
    for (const d of datas) {
      const dataStr = d.toISOString().slice(0, 10);
      const plantao = plantoesSup.find(
        (p) =>
          p.supervisor_id === supId &&
          dataStr >= p.data_inicio &&
          dataStr <= p.data_fim,
      );
      if (plantao)
        html += `<tr><td>${dataStr}</td><td>${supervisor.nome}</td><td>Plantão Supervisor</td><td>Período: ${plantao.data_inicio} a ${plantao.data_fim}</td></tr>`;
      const ausencia = ausenciasSup.find(
        (a) =>
          a.supervisor_id === supId && dataStr >= a.inicio && dataStr <= a.fim,
      );
      if (ausencia)
        html += `<tr><td>${dataStr}</td><td>${supervisor.nome}</td><td>${ausencia.tipo === "ferias" ? "Férias" : "Folga"}</td><td>${ausencia.motivo || "-"}</td></tr>`;
    }
  }
  html += `</tbody></table>`;
  return html;
}

// ====================== VISUALIZAR RELATÓRIO ======================
async function visualizarRelatorio(tipo) {
  if (tipo === "geral") {
    const mes = document.getElementById("relatorioMesGeral").value;
    if (!mes) return toast("Selecione um mês", "warning");
    const html = await gerarRelatorioGeralHTML(mes);
    document.getElementById("previewGeral").innerHTML = html;
  } else if (tipo === "tecnicos") {
    const mes = document.getElementById("relatorioMesTecnicos").value;
    const tecIds = Array.from(
      document.querySelectorAll("#listaTecnicosCheckbox input:checked"),
    ).map((cb) => parseInt(cb.value));
    if (!mes) return toast("Selecione um mês", "warning");
    if (tecIds.length === 0)
      return toast("Selecione pelo menos um técnico", "warning");
    const html = await gerarRelatorioTecnicosHTML(mes, tecIds);
    document.getElementById("previewTecnicos").innerHTML = html;
  } else if (tipo === "supervisores") {
    const mes = document.getElementById("relatorioMesSupervisores").value;
    const supIds = Array.from(
      document.querySelectorAll("#listaSupervisoresCheckbox input:checked"),
    ).map((cb) => parseInt(cb.value));
    if (!mes) return toast("Selecione um mês", "warning");
    if (supIds.length === 0)
      return toast("Selecione pelo menos um supervisor", "warning");
    const html = await gerarRelatorioSupervisoresHTML(mes, supIds);
    document.getElementById("previewSupervisores").innerHTML = html;
  }
}
window.visualizarRelatorio = visualizarRelatorio;

// ====================== EXPORTAÇÃO XLSX ======================
async function exportarRelatorioXLSX(tipo) {
  let url = "";
  let payload = {};

  if (tipo === "geral") {
    const mes = document.getElementById("relatorioMesGeral").value;
    if (!mes) return toast("Selecione um mês", "warning");
    url = "/api/xlsx_geral";
    payload = { mes };
  } else if (tipo === "tecnicos") {
    const mes = document.getElementById("relatorioMesTecnicos").value;
    const tecIds = Array.from(
      document.querySelectorAll("#listaTecnicosCheckbox input:checked"),
    ).map((cb) => parseInt(cb.value));
    if (!mes || tecIds.length === 0)
      return toast("Selecione um mês e pelo menos um técnico", "warning");
    url = "/api/xlsx_tecnicos";
    payload = { mes, tecnicos_ids: tecIds };
  } else if (tipo === "supervisores") {
    const mes = document.getElementById("relatorioMesSupervisores").value;
    const supIds = Array.from(
      document.querySelectorAll("#listaSupervisoresCheckbox input:checked"),
    ).map((cb) => parseInt(cb.value));
    if (!mes || supIds.length === 0)
      return toast("Selecione um mês e pelo menos um supervisor", "warning");
    url = "/api/xlsx_supervisores";
    payload = { mes, supervisores_ids: supIds };
  } else {
    return toast("Tipo de relatório inválido", "danger");
  }

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.message || "Erro ao gerar XLSX");
    }

    const blob = await response.blob();
    const downloadUrl = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = downloadUrl;
    const contentDisposition = response.headers.get("Content-Disposition");
    let filename = `relatorio_${tipo}.xlsx`;
    if (contentDisposition && contentDisposition.includes("filename=")) {
      filename = contentDisposition.split("filename=")[1].replace(/["']/g, "");
    }

    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(downloadUrl);
    toast("XLSX exportado com sucesso!", "success");
  } catch (error) {
    toast(error.message, "danger");
  }
}

window.exportarRelatorioXLSX = exportarRelatorioXLSX;

// ====================== EXPORTAÇÃO PDF ======================
async function exportarRelatorioPDF(tipo) {
  let elementoId =
    tipo === "geral"
      ? "previewGeral"
      : tipo === "tecnicos"
        ? "previewTecnicos"
        : "previewSupervisores";
  const elementoOriginal = document.getElementById(elementoId);
  if (!elementoOriginal || !elementoOriginal.innerHTML.trim())
    return toast("Visualize o relatório primeiro!", "warning");
  const maxHOriginal = elementoOriginal.style.maxHeight;
  const overflowOriginal = elementoOriginal.style.overflow;
  const heightOriginal = elementoOriginal.style.height;
  const transformOriginal = elementoOriginal.style.transform;
  const transformOriginOriginal = elementoOriginal.style.transformOrigin;
  const widthOriginal = elementoOriginal.style.width;
  elementoOriginal.style.maxHeight = "none";
  elementoOriginal.style.height = "auto";
  elementoOriginal.style.overflow = "visible";
  elementoOriginal.style.width = "130%";
  elementoOriginal.style.transform = "scale(0.75)";
  elementoOriginal.style.transformOrigin = "top left";
  const tabelas = elementoOriginal.querySelectorAll("table");
  tabelas.forEach((tab) => {
    tab.style.width = "100%";
    tab.style.maxHeight = "none";
    tab.style.overflow = "visible";
  });
  const opt = {
    margin: [10, 10, 10, 10],
    filename: `relatorio_${tipo}_${new Date().toISOString().slice(0, 10)}.pdf`,
    image: { type: "jpeg", quality: 0.98 },
    html2canvas: { scale: 2, useCORS: true, logging: false },
    jsPDF: { unit: "mm", format: "a3", orientation: "landscape" },
    pagebreak: { mode: ["avoid-all", "css", "legacy"] },
  };
  try {
    await new Promise((resolve) => setTimeout(resolve, 100));
    await html2pdf().set(opt).from(elementoOriginal).save();
    toast("PDF gerado com sucesso!", "success");
  } catch (error) {
    console.error("Erro no PDF:", error);
    toast("Erro ao gerar PDF", "danger");
  } finally {
    elementoOriginal.style.maxHeight = maxHOriginal;
    elementoOriginal.style.height = heightOriginal;
    elementoOriginal.style.overflow = overflowOriginal;
    elementoOriginal.style.width = widthOriginal;
    elementoOriginal.style.transform = transformOriginal;
    elementoOriginal.style.transformOrigin = transformOriginOriginal;
  }
}
window.exportarRelatorioPDF = exportarRelatorioPDF;

// ====================== ENVIO POR E-MAIL ======================
async function enviarRelatorioPorEmail() {
  let tipo = null;
  if (document.getElementById("tab-geral")?.style.display !== "none")
    tipo = "geral";
  else if (document.getElementById("tab-tecnicos")?.style.display !== "none")
    tipo = "tecnicos";
  else if (
    document.getElementById("tab-supervisores")?.style.display !== "none"
  )
    tipo = "supervisores";
  if (!tipo) return toast("Nenhuma aba de relatório ativa", "warning");
  const destinatario = document.getElementById("emailPara")?.value.trim();
  const cc = document.getElementById("emailCc")?.value.trim() || "";
  const assunto = document.getElementById("emailAssunto")?.value.trim();
  const corpo = document.getElementById("emailMensagem")?.value.trim();
  if (!destinatario)
    return toast("Informe o e-mail do destinatário", "warning");
  let htmlContent = "",
    mes = "";
  if (tipo === "geral") {
    mes = document.getElementById("relatorioMesGeral").value;
    if (!mes) return toast("Selecione o mês", "warning");
    htmlContent = await gerarRelatorioGeralHTML(mes);
  } else if (tipo === "tecnicos") {
    mes = document.getElementById("relatorioMesTecnicos").value;
    const tecIds = Array.from(
      document.querySelectorAll("#listaTecnicosCheckbox input:checked"),
    ).map((cb) => parseInt(cb.value));
    if (!mes || tecIds.length === 0)
      return toast("Selecione mês e pelo menos um técnico", "warning");
    htmlContent = await gerarRelatorioTecnicosHTML(mes, tecIds);
  } else {
    mes = document.getElementById("relatorioMesSupervisores").value;
    const supIds = Array.from(
      document.querySelectorAll("#listaSupervisoresCheckbox input:checked"),
    ).map((cb) => parseInt(cb.value));
    if (!mes || supIds.length === 0)
      return toast("Selecione mês e pelo menos um supervisor", "warning");
    htmlContent = await gerarRelatorioSupervisoresHTML(mes, supIds);
  }
  const tempDiv = document.createElement("div");
  tempDiv.innerHTML = htmlContent;
  tempDiv.style.padding = "20px";
  tempDiv.style.backgroundColor = "#fff";
  document.body.appendChild(tempDiv);
  const wb = XLSX.utils.book_new();
  if (tipo === "geral") {
    const ws1 = XLSX.utils.table_to_sheet(
      tempDiv.querySelector("table:first-of-type"),
    );
    const ws2 = XLSX.utils.table_to_sheet(
      tempDiv.querySelector("table:last-of-type"),
    );
    XLSX.utils.book_append_sheet(wb, ws1, "Cronograma");
    XLSX.utils.book_append_sheet(wb, ws2, "Resumo");
  } else {
    const ws = XLSX.utils.table_to_sheet(tempDiv.querySelector("table"));
    XLSX.utils.book_append_sheet(wb, ws, "Relatório");
  }
  const xlsxArray = XLSX.write(wb, { bookType: "xlsx", type: "array" });
  const xlsxBlob = new Blob([xlsxArray], {
    type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });
  const xlsxBase64 = await blobToBase64(xlsxBlob);
  const nomeXlsx = `relatorio_${tipo}_${mes.replace("-", "_")}.xlsx`;
  const pdfDiv = tempDiv.cloneNode(true);
  pdfDiv.style.width = "130%";
  pdfDiv.style.transform = "scale(0.75)";
  pdfDiv.style.transformOrigin = "top left";
  document.body.appendChild(pdfDiv);
  const opt = {
    margin: [10, 10, 10, 10],
    filename: `relatorio_${tipo}_${mes.replace("-", "_")}.pdf`,
    image: { type: "jpeg", quality: 0.98 },
    html2canvas: { scale: 2, useCORS: true },
    jsPDF: { unit: "mm", format: "a3", orientation: "landscape" },
  };
  let pdfBase64 = "";
  try {
    const pdfDataUri = await html2pdf()
      .set(opt)
      .from(pdfDiv)
      .outputPdf("datauristring");
    pdfBase64 = pdfDataUri.split(",")[1];
  } catch (e) {
    console.error(e);
    toast("Falha ao gerar PDF", "danger");
    document.body.removeChild(tempDiv);
    document.body.removeChild(pdfDiv);
    return;
  }
  document.body.removeChild(tempDiv);
  document.body.removeChild(pdfDiv);
  const payload = {
    destinatario,
    cc,
    assunto: assunto || "Relatório de Escala - CET",
    corpo: corpo || "Segue em anexo o relatório solicitado.",
    anexos: [
      { nome: nomeXlsx, base64: xlsxBase64 },
      {
        nome: `relatorio_${tipo}_${mes.replace("-", "_")}.pdf`,
        base64: pdfBase64,
      },
    ],
  };
  const btn = document.querySelector("#modalRelatorios .btn-primary");
  const textOriginal = btn ? btn.innerHTML : "";
  if (btn) {
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Enviando...';
    btn.disabled = true;
  }
  try {
    const response = await fetch("/api/enviar-relatorio", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const resultado = await response.json();
    if (response.ok)
      toast("Relatório enviado por e-mail com sucesso!", "success");
    else toast(resultado.error || "Erro ao enviar e-mail.", "danger");
  } catch (error) {
    console.error(error);
    toast("Erro de comunicação com o servidor.", "danger");
  } finally {
    if (btn) {
      btn.innerHTML = textOriginal;
      btn.disabled = false;
    }
  }
}
window.enviarRelatorioPorEmail = enviarRelatorioPorEmail;

// ====================== GERAÇÃO AUTOMÁTICA DE PLANTÕES ======================
window.gerarPlantoesAutomaticos = function () {
  abrirModal("modalConfirmarGeracao");
};

window.confirmarGeracaoAutomatica = async function () {
  const mesInput = document.getElementById("escalaMes").value;
  if (!mesInput) return toast("Selecione o mês", "warning");
  const [ano, mes] = mesInput.split("-");
  try {
    const res = await fetchAPI("/gerar-plantoes", "POST", {
      ano: parseInt(ano),
      mes: parseInt(mes),
    });
    toast(res.message || "Plantões gerados com sucesso!", "success");
    fecharModal("modalConfirmarGeracao");
    await atualizarDadosGerais();
    if (typeof carregarPlantoesTecnicos === "function")
      carregarPlantoesTecnicos(1);
    if (typeof carregarPlantoesSupervisores === "function")
      carregarPlantoesSupervisores(1);
    if (typeof renderCronograma === "function") renderCronograma();
    if (res.alertas && res.alertas.length) {
      setTimeout(() => res.alertas.forEach((a) => toast(a, "warning")), 500);
    }
  } catch (err) {
    toast(err.message || "Erro ao gerar plantões", "danger");
  }
};

// ====================== MODAL TROCA DE PLANTÃO ======================
window.abrirModalTrocaPlantao = async function (plantaoId) {
  try {
    const plantao = await fetchAPI(`/plantoes/${plantaoId}`);
    document.getElementById("trocaPlantaoId").value = plantaoId;
    document.getElementById("trocaInfoPlantao").value =
      `${plantao.tipo} - ${plantao.data || `${plantao.data_inicio} a ${plantao.data_fim}`}`;
    const selectOrigem = document.getElementById("trocaOrigem");
    const selectDestino = document.getElementById("trocaDestino");
    selectOrigem.innerHTML = "";
    selectDestino.innerHTML = "";
    if (plantao.tipo === "Supervisor") {
      const supervisoresAtivos = supervisores.filter((s) => s.ativo);
      supervisoresAtivos.forEach((sup) => {
        const opt = document.createElement("option");
        opt.value = sup.id;
        opt.textContent = sup.nome;
        if (sup.id === plantao.supervisor_id) opt.selected = true;
        selectOrigem.appendChild(opt.cloneNode(true));
        selectDestino.appendChild(opt);
      });
    } else {
      const tecnicosAtivos = tecnicos.filter((t) => t.ativo && t.pode_plantao);
      const dataPlantao = plantao.data;

      // 1. Preencher selectOrigem apenas com os técnicos escalados
      if (plantao.tecnicos_ids && plantao.tecnicos_ids.length > 0) {
        plantao.tecnicos_ids.forEach((tecId) => {
          const tec = tecnicos.find(t => t.id === tecId);
          if (tec) {
            const opt = document.createElement("option");
            opt.value = tec.id;
            opt.textContent = `${tec.nome} ${tec.equipe_id ? `(Eq ${getEquipeNumero(tec.equipe_id)})` : ""}`;
            opt.selected = true;
            selectOrigem.appendChild(opt);
          }
        });
      } else {
        const opt = document.createElement("option");
        opt.value = "";
        opt.textContent = "Nenhum técnico escalado";
        selectOrigem.appendChild(opt);
      }

      // 2. Preencher selectDestino com todos os técnicos disponíveis
      const tecnicosDisponiveis = tecnicosAtivos.filter(tec => {
        if (plantao.tecnicos_ids && plantao.tecnicos_ids.includes(tec.id)) return false;
        const temAusencia = ausencias.some(a => a.tecnico_id === tec.id && dataPlantao >= a.inicio && dataPlantao <= (a.fim || a.inicio));
        return !temAusencia;
      });
      if (tecnicosDisponiveis.length === 0) {
        const opt = document.createElement("option");
        opt.value = "";
        opt.textContent = "Nenhum técnico disponível para troca";
        selectDestino.appendChild(opt);
      } else {
        tecnicosDisponiveis.forEach((tec) => {
          const opt = document.createElement("option");
          opt.value = tec.id;
          opt.textContent = `${tec.nome} ${tec.equipe_id ? `(Eq ${getEquipeNumero(tec.equipe_id)})` : ""}`;
          selectDestino.appendChild(opt);
        });
      }
    }
    abrirModal("modalTrocaPlantao");
  } catch (err) {
    toast("Erro ao carregar dados para troca", "danger");
  }
};

window.efetuarTrocaDireta = async function () {
  const plantaoId = document.getElementById("trocaPlantaoId").value;
  const tipoPlantao = document
    .getElementById("trocaInfoPlantao")
    .value.includes("Supervisor")
    ? "supervisor"
    : "tecnico";
  let payload = {};
  if (tipoPlantao === "tecnico") {
    const origem = document.getElementById("trocaOrigem").value;
    const destino = document.getElementById("trocaDestino").value;
    if (!origem || !destino)
      return toast("Selecione origem e destino", "warning");
    payload = {
      tecnico_origem_id: parseInt(origem),
      tecnico_destino_id: parseInt(destino),
    };
  } else {
    const origem = document.getElementById("trocaOrigem").value;
    const destino = document.getElementById("trocaDestino").value;
    if (!origem || !destino)
      return toast("Selecione origem e destino", "warning");
    payload = {
      supervisor_origem_id: parseInt(origem),
      supervisor_destino_id: parseInt(destino),
    };
  }
  try {
    const res = await fetchAPI(
      `/plantoes/${plantaoId}/trocar`,
      "POST",
      payload,
    );
    toast(res.message, "success");
    fecharModal("modalTrocaPlantao");
    await atualizarDadosGerais();
    if (typeof tabEscalasAtiva !== "undefined") {
      if (tabEscalasAtiva === "tecnicos") carregarPlantoesTecnicos(1);
      else carregarPlantoesSupervisores(1);
    }
    if (typeof renderCronograma === "function") renderCronograma();
  } catch (err) {
    toast(err.message, "danger");
  }
};
