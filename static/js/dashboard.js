async function carregarDashboard() {
  try {
    const stats = await fetchAPI("/dashboard/stats");
    const plantoesHoje = await fetchAPI("/dashboard/plantoes-hoje");
    const tecnicosAgora = await fetchAPI("/dashboard/tecnicos-agora");
    const proximos = await fetchAPI("/dashboard/proximos-plantoes");
    const alertas = await fetchAPI("/dashboard/alertas");

    // === STATS ===
    document.getElementById("statGrid").innerHTML = `
            <div class="card" style="text-align:center;">
                <h1 style="font-size:2.8rem; color:var(--primary);">${stats.supervisores_disponiveis}</h1>
                <p>Supervisores Disponíveis</p>
            </div>
            <div class="card" style="text-align:center;">
                <h1 style="font-size:2.8rem; color:#10b981;">${stats.equipes_disponiveis}</h1>
                <p>Equipes Ativas</p>
            </div>
            <div class="card" style="text-align:center;">
                <h1 style="font-size:2.8rem; color:#f59e0b;">${stats.tecnicos_disponiveis}</h1>
                <p>Técnicos Agora</p>
            </div>
            <div class="card" style="text-align:center;">
                <h1 style="font-size:2.8rem; color:#8b5cf6;">${stats.plantoes_hoje_count}</h1>
                <p>Plantões Hoje</p>
            </div>
        `;

    // === PLANTÕES DE HOJE ===
    let htmlHoje = "";
    if (plantoesHoje.length === 0) {
      htmlHoje =
        '<p style="text-align:center; padding:30px;">Nenhum plantão hoje.</p>';
    } else {
      for (const p of plantoesHoje) {
        if (p.tipo === "Supervisor") {
          htmlHoje += `<div style="padding:16px; background:#f0f9ff; border-left:5px solid #6366f1; margin-bottom:12px;">
                        <strong>Supervisor • ${p.data_inicio || p.data}</strong><br>
                        ${p.supervisor_nome || "Não definido"}
                    </div>`;
        } else {
          htmlHoje += `<div style="padding:16px; background:#f8fafc; border-left:5px solid #3b82f6; margin-bottom:12px;">
                        <strong>${p.tipo} — Equipe ${p.equipe_id || "?"}</strong><br>
                        <small>Técnicos: ${(p.tecnicos_nomes || []).join(", ")}</small>
                    </div>`;
        }
      }
    }
    document.getElementById("plantaoHojeContainer").innerHTML = htmlHoje;

    // === TÉCNICOS DISPONÍVEIS AGORA ===
    let htmlTecnicos = "";
    if (tecnicosAgora.length === 0) {
      htmlTecnicos =
        '<p style="text-align:center; padding:40px 20px; color:#64748b; font-style:italic;">Nenhum técnico disponível no momento.</p>';
    } else {
      htmlTecnicos = '<div style="padding-right:4px;">';

      tecnicosAgora.forEach((t) => {
        const equipeInfo = t.equipe_numero
          ? `Equipe ${t.equipe_numero}`
          : "Sem equipe";

        htmlTecnicos += `
                    <div class="tecnico-item">
                        <div>
                            <strong>${t.nome}</strong><br>
                            <small>${equipeInfo}</small>
                        </div>
                        <div class="horario-badge">
                            ${t.horario_inicio} — ${t.horario_fim}
                        </div>
                    </div>`;
      });

      htmlTecnicos += "</div>";
    }
    document.getElementById("equipesAgora").innerHTML = htmlTecnicos;

    // === PRÓXIMOS PLANTÕES (melhorado) ===
    const hojeStr = new Date().toISOString().split("T")[0];
    const futuros = proximos
      .filter((p) => {
        const dataPlantao = p.data || p.data_inicio;
        return dataPlantao && dataPlantao >= hojeStr;
      })
      .slice(0, 4); // aumentado para 4

    let htmlProx = "";
    if (futuros.length === 0) {
      htmlProx =
        '<p style="text-align:center; padding:40px 20px; color:#64748b;">Nenhum plantão futuro agendado.</p>';
    } else {
      futuros.forEach((p) => {
        const data = p.data
          ? formatarDataBR(p.data)
          : formatarDataBR(p.data_inicio);
        const tipoClasses = {
          P1: "tipo-p1",
          P2: "tipo-p2",
          PK: "tipo-pk",
          FC: "tipo-fc",
        };

        let tipoDisplay;
        let corBorda;

        if (p.tipo === "Supervisor") {
          tipoDisplay = `<span style="color:#6366f1; font-weight:600;">Supervisor</span>`;
          corBorda = "#6366f1";
        } else {
          const cls = tipoClasses[p.tipo] || "tipo-p2";
          tipoDisplay = `<span class="${cls}">${p.tipo}</span>`;

          corBorda = {
            "tipo-p1": "#ef4444",
            "tipo-p2": "#f59e0b",
            "tipo-pk": "#ddbb55",
            "tipo-fc": "#6b7280",
          }[cls];
        }

        let detalhes = "";
        if (p.tipo === "Supervisor") {
          detalhes = p.supervisor_nome
            ? `<small>${p.supervisor_nome}</small>`
            : "";
        } else {
          detalhes =
            p.tecnicos_nomes && p.tecnicos_nomes.length
              ? `<small>${p.tecnicos_nomes.join(", ")}</small>`
              : `<small>Equipe ${p.equipe_id || "?"}</small>`;
        }

        htmlProx += `
                    <div style="padding:16px; background:#f8fafc; border-left:5px solid #3b82f6; margin-bottom:12px; border-radius:12px;">
                        <strong>${data}</strong> — ${tipoDisplay}<br>
                        ${detalhes}
                    </div>`;
      });
    }
    document.getElementById("proximosPlantoes").innerHTML = htmlProx;

    // === ALERTAS (MAIS CHAMATIVO) ===
    const listaAlertas = document.getElementById("listaAlertas");
    if (alertas.length === 0) {
      listaAlertas.innerHTML = `
                <li style="background:#f0fdf4; border-left-color:#4ade80; color:#166534; text-align:center; padding:20px;">
                    ✅ Nenhum alerta no momento. Tudo está em ordem.
                </li>`;
    } else {
      listaAlertas.innerHTML = alertas
        .map((a) => {
          let html = `
                    <li>
                        <div style="font-weight:500; margin-bottom:8px;">${a.mensagem}</div>`;

          // Botão de editar se for plantão desfalcado
          if (
            a.tipo === "plantao_desfalcado" &&
            a.dados &&
            a.dados.plantao_id
          ) {
            html += `
                        <button onclick="editarPlantaoAlerta('${a.dados.plantao_id}')" 
                                class="btn-alerta-editar">
                            <i class="fas fa-edit"></i> Editar Plantão
                        </button>`;
          }
          html += "</li>";
          return html;
        })
        .join("");
    }
  } catch (e) {
    console.error(e);
    toast("Erro ao carregar dashboard", "danger");
  }
}

// ==================== FUNÇÃO PARA EDITAR PLANTÃO A PARTIR DO ALERTA ====================
window.editarPlantaoAlerta = async function (plantaoId) {
  if (!plantaoId) {
    toast("ID do plantão inválido", "danger");
    return;
  }

  try {
    await editarPlantao(plantaoId); // Usa a função existente em escalas.js
  } catch (e) {
    console.error(e);
    toast("Erro ao abrir edição do plantão", "danger");
  }
};

// ==================== ATUALIZAÇÃO EM TEMPO REAL ====================
let dashboardInterval = null;

function iniciarAtualizacaoTempoReal() {
  if (dashboardInterval) clearInterval(dashboardInterval);
  dashboardInterval = setInterval(() => {
    if (
      document.getElementById("section-dashboard").classList.contains("active")
    ) {
      carregarDashboard();
    }
  }, 30000);
}

function pararAtualizacaoTempoReal() {
  if (dashboardInterval) clearInterval(dashboardInterval);
}

// ==================== EXPORTAÇÕES ====================
window.carregarDashboard = carregarDashboard;
window.iniciarAtualizacaoTempoReal = iniciarAtualizacaoTempoReal;
window.pararAtualizacaoTempoReal = pararAtualizacaoTempoReal;
