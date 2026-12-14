let calendar = null;

async function iniciarCalendario() {
  const container = document.getElementById("calendar");
  if (!container) return;
  if (calendar) calendar.destroy();

  // Obter primeiro e último dia do mês atual
  const hoje = new Date();
  const ano = hoje.getFullYear();
  const mes = hoje.getMonth(); // 0-11
  const primeiroDia = new Date(ano, mes, 1).toISOString().slice(0, 10);
  const proximoAno = mes === 12 ? ano + 1 : ano;
  const proximoMes = mes === 12 ? 1 : mes + 1;
  const ultimoDia = new Date(proximoAno, proximoMes, 0)
    .toISOString()
    .slice(0, 10);

  const plantoesMes = await carregarPlantoesPorPeriodo(primeiroDia, ultimoDia);
  const events = await construirEventos(plantoesMes); // agora ele espera o array real!

  calendar = new FullCalendar.Calendar(container, {
    initialView: "dayGridMonth",
    locale: "pt-br",
    height: "auto",
    headerToolbar: {
      left: "prev,next today",
      center: "title",
      right: "dayGridMonth,dayGridWeek",
    },
    events: events,
    eventDisplay: "block",
    dayMaxEvents: 4,
    moreLinkText: "mais",
    dateClick: (info) => abrirModalPlantao(null, info.dateStr),
    eventClick: (info) => alert(info.event.title),
  });
  calendar.render();
}
async function carregarPlantoesPorPeriodo(start_date, end_date) {
  let url = `/plantoes?start_date=${start_date}&end_date=${end_date}&per_page=100`;
  const data = await fetchAPI(url);
  return data.itens || data || [];
}
async function construirEventos(plantoes) {
  // <-- recebe o array
  const evs = [];
  const anoAtual = new Date().getFullYear();
  await carregarFeriados(anoAtual);

  const LABEL_TIPO = {
    ferias: "Férias",
    folga: "Folga",
  };

  ausencias.forEach((a) => {
    if (a.tecnico_id) {
      const tecnico = tecnicos.find((t) => t.id === a.tecnico_id);
      if (!tecnico) return;
      const fimExclusivo = new Date(a.fim + "T00:00:00");
      fimExclusivo.setDate(fimExclusivo.getDate() + 1);
      evs.push({
        id: `ausencia-${a.id}`,
        title: `${LABEL_TIPO[a.tipo] ?? "Ausência"}: ${tecnico.nome}`,
        start: a.inicio,
        end: fimExclusivo.toISOString().slice(0, 10),
        allDay: true,
        backgroundColor: "#e0e7ff",
        textColor: "#4338ca",
        extendedProps: { motivo: a.motivo, tipo: a.tipo },
      });
    }

    if (a.supervisor_id) {
      const sup = supervisores.find((s) => s.id === a.supervisor_id);
      if (!sup) return;
      const fimExclusivo = new Date(a.fim + "T00:00:00");
      fimExclusivo.setDate(fimExclusivo.getDate() + 1);
      evs.push({
        id: `ausencia-${a.id}`,
        title: `${LABEL_TIPO[a.tipo] ?? "Ausência"}: ${sup.nome}`,
        start: a.inicio,
        end: fimExclusivo.toISOString().slice(0, 10),
        allDay: true,
        backgroundColor: "#e0e7ff",
        textColor: "#4338ca",
        extendedProps: { motivo: a.motivo, tipo: a.tipo },
      });
    }
  });

  const feriados = feriadosCache[anoAtual] || [];
  feriados.forEach((f) =>
    evs.push({
      title: f.name,
      start: f.date,
      allDay: true,
      display: "background",
      backgroundColor: "#f2cc85",
    }),
  );

  const CORES_POR_TIPO = {
    P1: "#ef4444",
    P2: "#f97316",
    PK: "#ddbb55",
    FC: "#bbff55",
  };

  plantoes.forEach((p) => {
    // usa o parâmetro recebido
    if (
      p.tipo === "P1" ||
      p.tipo === "P2" ||
      p.tipo === "PK" ||
      p.tipo === "FC"
    ) {
      const nomes = (p.tecnicos || []).map((t) => t.nome).filter(Boolean);
      const titleHtml =
        nomes.length > 0 ? `${p.tipo}: ${nomes.join(" e ")}` : p.tipo;

      evs.push({
        title: titleHtml,
        start: p.data,
        backgroundColor: CORES_POR_TIPO[p.tipo] ?? "#94a3b8",
        textColor: p.tipo === "FC" ? "#000" : "#fff",
      });
    }
    if (p.tipo === "Supervisor") {
      const supervisor = supervisores.find((s) => s.id === p.supervisor_id);
      const title = supervisor
        ? `Supervisor: ${supervisor.nome}`
        : "Supervisor";
      evs.push({
        title: title,
        start: p.data_inicio,
        end: p.data_fim,
        allDay: true,
        backgroundColor: "#33a145",
        textColor: "#fff",
      });
    }
  });
  return evs;
}

window.iniciarCalendario = iniciarCalendario;
