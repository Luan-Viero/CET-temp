// ===== Helpers de ausência (tooltip) e modo público =====
const MOTIVOS_AUSENCIA = {
  atestado_medico: "Atestado Médico",
  atestado_obito: "Atestado de Óbito",
  licenca_casamento: "Licença Casamento",
  licenca_maternidade_paternidade: "Licença Maternidade/Paternidade",
  treinamento: "Treinamento",
  comparecimento_justica: "Comparecimento à Justiça",
  folga_sindicato: "Folga do Sindicato",
  desconto_em_horas: "Desconto em Horas",
  outros: "Outros",
};
function descricaoAusencia(a) {
  const tipo = a.tipo === "ferias" ? "Férias" : "Folga";
  const motivo = a.motivo ? MOTIVOS_AUSENCIA[a.motivo] || a.motivo : "";
  return motivo ? `${tipo} — ${motivo}` : tipo;
}
function ehModoPublico() {
  return window.CET_PUBLICO === true;
}
function escAttr(s) {
  return String(s)
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;");
}

// Mostra detalhes ao tocar (somente leitura) – usado no painel público (celular não tem hover)
function mostrarInfoCelula(el) {
  const box = document.getElementById("cronoInfo");
  if (!box || !el) return;
  const info = el.getAttribute("data-info");
  if (!info) {
    box.style.display = "none";
    return;
  }
  const nome =
    el
      .closest("tr")
      ?.querySelector("td:first-child strong, td:first-child")
      ?.childNodes[0]?.textContent?.trim() || "";
  box.textContent = `${nome}: ${info}`;
  box.style.display = "block";
}

function normalizarNumeroEquipe(v) {
  if (v === null || v === undefined || v === "" || v === false) return null;
  const n = Number(v);
  if (!Number.isFinite(n) || n <= 0) return null;
  return n;
}

function ordenarTecnicosPorEquipe(lista) {
  return [...lista].sort((a, b) => {
    const numA = normalizarNumeroEquipe(a.equipe_id);
    const numB = normalizarNumeroEquipe(b.equipe_id);
    const hasA = numA != null;
    const hasB = numB != null;
    if (hasA !== hasB) return hasA ? -1 : 1;
    if (hasA) {
      const diff = Number(numA) - Number(numB);
      if (diff !== 0) return diff;
    }
    return (a.nome || "").localeCompare(b.nome || "", "pt-BR");
  });
}

async function renderCronograma() {
  const mesInput = document.getElementById("cronoMes").value;
  if (!mesInput) return;
  const [ano, mesNum] = mesInput.split("-").map(Number);
  await carregarFeriados(ano);

  // Buscar plantões apenas do mês selecionado
  const primeiroDia = `${ano}-${String(mesNum).padStart(2, "0")}-01`;
  const ultimoDia = `${ano}-${String(mesNum).padStart(2, "0")}-${new Date(ano, mesNum, 0).getDate()}`;
  plantoesCache = await carregarPlantoesPorPeriodo(primeiroDia, ultimoDia);

  const hoje = new Date();
  const diaHoje = hoje.getDate();
  const mesHoje = String(hoje.getMonth() + 1).padStart(2, "0");
  const anoHoje = hoje.getFullYear();
  const diasNoMes = new Date(ano, mesNum, 0).getDate();

  let html = `<table class="crono-table"><thead><tr>`;
  html += `<th style="min-width:240px;">Nome</th>`;
  for (let d = 1; d <= diasNoMes; d++) {
    const dataStr = `${ano}-${String(mesNum).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
    const feriado = ehFeriado(dataStr);
    const diaSemana = new Date(ano, mesNum - 1, d).getDay(); // 0=domingo, 6=sábado
    let thClass = "";
    if (
      parseInt(ano) === anoHoje &&
      mesNum === parseInt(mesHoje) &&
      d === diaHoje
    )
      thClass += " dia-atual";
    if (feriado) thClass += " feriado";
    if (diaSemana === 6) thClass += " sabado";
    else if (diaSemana === 0) thClass += " domingo";
    html += `<th class="${thClass.trim()}">${d}</th>`;
  }
  html += `</tr></thead><tbody>`;

  // Técnicos
  ordenarTecnicosPorEquipe(tecnicos).forEach((t) => {
    // tecnicos.forEach((t) => {
    const eq = equipes.find((e) => e.id === t.equipe_id);
    html += `<tr><td>${t.nome}<br><small>${eq ? `Equipe ${eq.numero}` : ""}</small></td>`;
    for (let d = 1; d <= diasNoMes; d++) {
      const dataStr = `${ano}-${String(mesNum).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const feriado = ehFeriado(dataStr);
      const diaSemana = new Date(ano, mesNum - 1, d).getDay();
      const isHoje =
        parseInt(ano) === anoHoje &&
        mesNum === parseInt(mesHoje) &&
        d === diaHoje;
      let classe = "",
        texto = "";
      // Plantão
      const plantao = plantoesCache.find(
        (p) =>
          p.data === dataStr &&
          (p.tipo === "P1" ||
            p.tipo === "P2" ||
            p.tipo === "PK" ||
            p.tipo === "FC") &&
          p.tecnicos_ids?.includes(t.id),
      );
      if (plantao) {
        classe = plantao.tipo;
        texto = plantao.tipo;
      }
      // Ausência (sobrescreve plantão)
      const ausencia = ausencias.find(
        (a) =>
          a.tecnico_id === t.id &&
          dataStr >= a.inicio &&
          dataStr <= (a.fim || a.inicio),
      );
      let infoAttr = "";
      if (plantao) {
        const tipo = plantao.tipo;
        if (tipo === "P1" || tipo === "P2") {
          infoAttr = `Plantão ${tipo}`;
        } else if (tipo === "PK") {
          infoAttr = "Pênalti";
        } else if (tipo === "FC") {
          infoAttr = "Folga Compensatória";
        }
      }
      if (ausencia) {
        classe = ausencia.tipo === "ferias" ? "Férias" : "Folga";
        texto = "F";
        infoAttr = descricaoAusencia(ausencia);
      } else if (
        plantao &&
        ((mesNum === 12 && d === 25) || (mesNum === 1 && d === 1))
      ) {
        classe += " especial"; // plantão de Natal / Ano Novo
        infoAttr += " (Plantão especial)";
      }
      // Construir classes para a célula
      let tdClass = "";
      if (feriado) tdClass += " feriado";
      if (isHoje) tdClass += " dia-atual-celula";
      html += `<td class="${tdClass.trim()}">
                        <div class="crono-cell ${classe}" ${infoAttr ? `title="${escAttr(infoAttr)}" data-info="${escAttr(infoAttr)}"` : ""} ${ehModoPublico() ? 'onclick="mostrarInfoCelula(this)"' : `onclick="editarCelula(${t.id},'${dataStr}','tecnico',event)"`}>${texto}</div>
                     </td>`;
    }
    html += `</tr>`;
  });

  // Supervisores
  supervisores
    .filter((s) => s.ativo)
    .forEach((sup) => {
      html += `<tr style="background:#f0f9ff;"><td><strong>${sup.nome}</strong><br><small>Supervisor</small></td>`;
      for (let d = 1; d <= diasNoMes; d++) {
        const dataStr = `${ano}-${String(mesNum).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
        const feriado = ehFeriado(dataStr);
        const diaSemana = new Date(ano, mesNum - 1, d).getDay();
        const isHoje =
          parseInt(ano) === anoHoje &&
          mesNum === parseInt(mesHoje) &&
          d === diaHoje;
        let classe = "",
          texto = "";
        // Plantão supervisor
        const plantaoSup = plantoesCache.find(
          (p) =>
            p.tipo === "Supervisor" &&
            p.supervisor_id === sup.id &&
            dataStr >= p.data_inicio &&
            dataStr <= p.data_fim,
        );
        if (plantaoSup) {
          classe = "supervisor";
          texto = "PS";
        }
        // Ausência supervisor
        const ausenciaSup = ausencias.find(
          (a) =>
            a.supervisor_id === sup.id &&
            dataStr >= a.inicio &&
            dataStr <= a.fim,
        );
        let infoSup = plantaoSup ? "Plantão Supervisor" : "";
        if (ausenciaSup) {
          classe = ausenciaSup.tipo === "ferias" ? "Férias" : "Folga";
          texto = "F";
          infoSup = descricaoAusencia(ausenciaSup);
        } else if (
          plantaoSup &&
          ((mesNum === 12 && d === 25) || (mesNum === 1 && d === 1))
        ) {
          classe += " especial"; // plantão de Natal / Ano Novo
          infoSup += " (Plantão especial)";
        }
        let tdClass = "";
        if (feriado) tdClass += " feriado";
        if (isHoje) tdClass += " dia-atual-celula";
        if (diaSemana === 6) tdClass += " sabado";
        else if (diaSemana === 0) tdClass += " domingo";
        html += `<td class="${tdClass.trim()}"><div class="crono-cell ${classe}" ${infoSup ? `title="${escAttr(infoSup)}" data-info="${escAttr(infoSup)}"` : ""} ${ehModoPublico() ? 'onclick="mostrarInfoCelula(this)"' : `onclick="editarCelula(${sup.id},'${dataStr}','supervisor',event)"`}>${texto}</div></td>`;
      }
      html += `</tr>`;
    });
  html += `</tbody></table>`;
  document.getElementById("cronoContainer").innerHTML = html;
}
let plantaoSelecionadoParaTroca = null;
async function editarCelula(id, dataStr, tipoPessoa, event) {
  // Painel público: somente leitura, nunca altera nada
  if (ehModoPublico())
    return mostrarInfoCelula(event?.target?.closest?.(".crono-cell"));
  const targetCell = event?.target?.closest?.(".crono-cell");
  const isAusencia =
    targetCell &&
    (targetCell.classList.contains("Férias") ||
      targetCell.classList.contains("Folga"));
  if (isAusencia) {
    const dataCell = new Date(dataStr);
    const hoje = new Date();
    hoje.setHours(0, 0, 0, 0);
    if (dataCell < hoje)
      return toast("Não é possível remover ausências passadas", "warning");

    let ausencia;
    if (tipoPessoa === "tecnico")
      ausencia = ausencias.find(
        (a) =>
          a.tecnico_id === id &&
          dataStr >= a.inicio &&
          dataStr <= (a.fim || a.inicio),
      );
    else
      ausencia = ausencias.find(
        (a) =>
          a.supervisor_id === id && dataStr >= a.inicio && dataStr <= a.fim,
      );
    if (ausencia && confirm(`Remover ${ausencia.tipo}?`)) {
      await fetchAPI(`/ausencias/${ausencia.id}`, "DELETE");
      await carregarAusencias();
      renderCronograma();
      toast("Ausência removida", "success");
      if (
        document
          .getElementById("section-dashboard")
          .classList.contains("active")
      )
        carregarDashboard();
    }
    return;
  }
  if (tipoPessoa !== "tecnico")
    return toast("Funcionalidade para supervisor em breve", "info");
  const dataPlantao = new Date(dataStr);
  const hoje = new Date();
  hoje.setHours(0, 0, 0, 0);
  if (dataPlantao < hoje)
    return toast("Não é possível alterar plantões passados", "warning");
  const plantao = plantoesCache.find(
    (p) =>
      (p.tipo === "P1" ||
        p.tipo === "P2" ||
        p.tipo === "PK" ||
        p.tipo === "FC") &&
      p.data === dataStr,
  );
  if (!plantao) return toast("Nenhum plantão nesta data", "warning");
  if (!plantao.tecnicos_ids?.includes(parseInt(id)))
    return toast("Técnico não escalado", "warning");
  plantaoSelecionadoParaTroca = {
    plantaoId: plantao.id,
    tecnicoId: parseInt(id),
    data: dataStr,
  };
  const outrosNomes = plantao.tecnicos_ids
    .filter((tecId) => tecId !== parseInt(id))
    .map((tecId) => tecnicos.find((t) => t.id === tecId)?.nome)
    .join(", ");
  const htmlModal = `<div style="text-align:center;"><h2>${dataStr.split("-").reverse().join("/")} — ${plantao.tipo}</h2><p>Técnico: ${tecnicos.find((t) => t.id === parseInt(id))?.nome}</p><p>Com: ${outrosNomes || "nenhum outro"}</p><p>Deseja trocar?</p></div>`;
  document.getElementById("conteudoInfoPlantao").innerHTML = htmlModal;
  abrirModal("modalInfoPlantao");
}
function iniciarTrocaDoCronograma() {
  fecharModal("modalInfoPlantao");
  if (plantaoSelecionadoParaTroca)
    abrirModalTrocaPlantao(plantaoSelecionadoParaTroca.plantaoId);
}

async function carregarAusencias() {
  try {
    const data = await fetchAPI("/ausencias");
    ausencias = data.itens; // ou data.ausencias, data.data – veja qual chave sua API retorna
  } catch (e) {
    ausencias = [];
  }
}
async function salvarAusencia() {
  const tipoPessoa = document.getElementById("ausenciaTipoPessoa").value;
  let payload = {
    tipo: document.getElementById("ausenciaTipo").value,
    motivo: document.getElementById("ausenciaMotivo").value,
    inicio: document.getElementById("ausenciaInicio").value,
    fim: document.getElementById("ausenciaFim").value,
  };
  if (
    payload.tipo === "folga" &&
    (!payload.motivo || payload.motivo.trim() === "")
  )
    return toast("Para folga, é necessário informar o motivo", "warning");
  if (!payload.inicio || !payload.fim)
    return toast("Datas obrigatórias", "danger");
  if (payload.inicio > payload.fim)
    return toast("Data início > data fim", "danger");
  if (tipoPessoa === "tecnico") {
    const tecnicoId = document.getElementById("ausenciaTecnico").value;
    if (!tecnicoId) return toast("Selecione técnico", "danger");
    payload.tecnico_id = parseInt(tecnicoId);
  } else {
    const supervisorId = document.getElementById("ausenciaSupervisor").value;
    if (!supervisorId) return toast("Selecione supervisor", "danger");
    payload.supervisor_id = parseInt(supervisorId);
  }
  try {
    await fetchAPI("/ausencias", "POST", payload);
    toast("Ausência registrada", "success");
    fecharModal("modalAusencia");
    await atualizarDadosGerais();
    await carregarAusencias();
    renderCronograma();
    if (
      document.getElementById("section-dashboard").classList.contains("active")
    )
      carregarDashboard();
  } catch (e) {
    toast("Erro ao salvar ausência", "danger");
  }
}
function mudarMes(delta) {
  const input = document.getElementById("cronoMes");
  let [ano, mes] = input.value.split("-").map(Number);
  mes += delta;
  if (mes > 12) {
    mes = 1;
    ano++;
  }
  if (mes < 1) {
    mes = 12;
    ano--;
  }
  input.value = `${ano}-${mes.toString().padStart(2, "0")}`;
  renderCronograma();
}
function atualizarTipoAusencia() {
  const tipo = document.getElementById("ausenciaTipoPessoa").value;
  document.getElementById("grupoTecnicoAusencia").style.display =
    tipo === "tecnico" ? "block" : "none";
  document.getElementById("grupoSupervisorAusencia").style.display =
    tipo === "supervisor" ? "block" : "none";
}
function popularPessoasAusencia() {
  const selTec = document.getElementById("ausenciaTecnico");
  if (selTec) {
    selTec.innerHTML = '<option value="">Selecione...</option>';
    tecnicos
      .filter((t) => t.ativo)
      .sort((a, b) => a.nome.localeCompare(b.nome))
      .forEach((t) => {
        selTec.innerHTML += `<option value="${t.id}">${t.nome}${t.equipe_id ? ` (Eq ${getEquipeNumero(t.equipe_id)})` : ""}</option>`;
      });
  }
  const selSup = document.getElementById("ausenciaSupervisor");
  if (selSup) {
    selSup.innerHTML = '<option value="">Selecione...</option>';
    supervisores
      .filter((s) => s.ativo)
      .forEach(
        (s) =>
          (selSup.innerHTML += `<option value="${s.id}">${s.nome}</option>`),
      );
  }
}

window.mostrarInfoCelula = mostrarInfoCelula;
window.renderCronograma = renderCronograma;
window.editarCelula = editarCelula;
window.iniciarTrocaDoCronograma = iniciarTrocaDoCronograma;
window.carregarAusencias = carregarAusencias;
window.salvarAusencia = salvarAusencia;
window.mudarMes = mudarMes;
window.atualizarTipoAusencia = atualizarTipoAusencia;
window.popularPessoasAusencia = popularPessoasAusencia;
