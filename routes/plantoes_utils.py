from datetime import datetime, time, timedelta
from models import Ausencia, db, Equipe, Plantao, PlantaoTecnico, RodizioEq
from routes.utils import _format_date_br

MIN_REST_HOURS = 11

_SHIFT_WINDOWS = {
    "P1": ("18:00", 1, "18:00"),
    "P2": ("08:00", 1, "08:00"),
    "PK": ("08:00", 0, "18:00"),
}


def _dias_no_intervalo(inicio, fim):
    """Gera todas as datas (date) no intervalo [inicio, fim]."""
    delta = (fim - inicio).days
    return [inicio + timedelta(days=i) for i in range(delta + 1)]


def _disponivel_periodo(
    tecnico_id=None, supervisor_id=None, inicio=None, fim=None
):
    """
    Retorna True se o técnico não tem férias nem folgas em nenhum dia do intervalo.
    """
    if tecnico_id:
        # Para técnico: verifica somente o dia do plantão (inicio)
        if db.session.query(
            Ausencia.query.filter(
                Ausencia.tecnico_id == tecnico_id,
                Ausencia.inicio <= inicio,
                Ausencia.fim >= inicio,
            ).exists()
        ).scalar():
            return False
        return True

    elif supervisor_id:
        # Para supervisor: verifica todos os dias do intervalo
        for dia in _dias_no_intervalo(inicio, fim):
            if db.session.query(
                Ausencia.query.filter(
                    Ausencia.supervisor_id == supervisor_id,
                    Ausencia.inicio <= dia,
                    Ausencia.fim >= dia,
                ).exists()
            ).scalar():
                return False
        return True
    return True  # nenhum ID informado


def _shift_window(tipo, data):
    """Retorna (inicio_datetime, fim_datetime) ou None se o tipo não tem janela."""
    if tipo not in _SHIFT_WINDOWS:
        return None
    s, off, e = _SHIFT_WINDOWS[tipo]
    sh, sm = map(int, s.split(":"))
    eh, em = map(int, e.split(":"))
    return (
        datetime.combine(data, time(sh, sm)),
        datetime.combine(data + timedelta(days=off), time(eh, em)),
    )


def _em_conflito(tecnico_id, inicio, fim, plantao_atual_id=None, tipo=None):
    """
    Conflito entre novo plantão (tipo, inicio) e os existentes do técnico.
    Regras:
      - sobreposição de janelas → conflito
      - < 11h entre fim de um e início do outro → conflito
      - PK em D bloqueia qualquer plantão em D+1 (e vice-versa)
      - FC não bloqueia nada
    Se tipo=None (legado), cai para comparação por data exata.
    """
    alocacoes = PlantaoTecnico.query.filter_by(tecnico_id=tecnico_id).all()
    for aloc in alocacoes:
        plantao = Plantao.query.get(aloc.plantao_id)
        if not plantao or (
            plantao_atual_id and plantao.id == plantao_atual_id
        ):
            continue
        if plantao.tipo not in ("P1", "P2", "PK", "FC"):
            continue
        if plantao.tipo == "FC" or tipo == "FC":
            continue

        if tipo is None:
            if plantao.data == inicio:
                return True
            continue

        if plantao.tipo == "PK" and inicio == plantao.data + timedelta(days=1):
            return True
        if tipo == "PK" and plantao.data == inicio + timedelta(days=1):
            return True

        ex = _shift_window(plantao.tipo, plantao.data)
        nw = _shift_window(tipo, inicio)
        if ex is None or nw is None:
            continue

        ex_s, ex_e = ex
        (
            nw_s,
            nw_e,
        ) = nw

        if ex_s < nw_e and nw_s < ex_e:
            return True
        if ex_e <= nw_s:
            if (nw_s - ex_e).total_seconds() / 3600 < MIN_REST_HOURS:
                return True
        elif nw_e <= ex_s:
            if (ex_s - nw_e).total_seconds() / 3600 < MIN_REST_HOURS:
                return True
    return False


def _calcular_pontuacao(tecnico, data_ref, ultimo_pendente=None):
    """
    Retorna a pontuação do técnico baseada nos dias corridos desde o último plantão.
    Se nunca fez plantão, usa um valor alto (365).
    """
    # Último plantão pendente nesta execução
    data_ultimo_pendente = (
        ultimo_pendente.get(tecnico.id) if ultimo_pendente else None
    )
    if data_ultimo_pendente and data_ultimo_pendente > data_ref:
        data_ultimo_pendente = None

    ultimo_banco = (
        db.session.query(Plantao.data)
        .join(PlantaoTecnico, PlantaoTecnico.plantao_id == Plantao.id)
        .filter(PlantaoTecnico.tecnico_id == tecnico.id)
        .filter(Plantao.data <= data_ref)
        .filter(Plantao.tipo != "FC")
        .order_by(Plantao.data.desc())
        .first()
    )
    data_ultimo_banco = ultimo_banco[0] if ultimo_banco else None

    # Seleciona a data mais recente entre as duas fontes
    datas = [
        d for d in [data_ultimo_banco, data_ultimo_pendente] if d is not None
    ]
    if not datas:
        return 365  # nunca fez plantão
    return (data_ref - max(datas)).days


def _selecionar_tecnicos_plantao(
    data,
    tipo,
    candidatos,
    equipes,  # mantido para compatibilidade, não utilizado
    tecnicos_reservados=None,
    ultimo_pendente=None,
):
    """
    Seleciona técnicos para um plantão, respeitando a regra de não cruzar equipes.
    Se a equipe âncora (primeiro escolhido ou reservados) não tiver 2 técnicos,
    aloca apenas os disponíveis e emite alerta.
    """

    # # ===========================================
    # # DEBUG: imprimir dados recebidos
    # print(f"\n--- _selecionar_tecnicos_plantao: data={data}, tipo={tipo} ---")
    # print(f"tecnicos_reservados = {tecnicos_reservados}")
    # print(f"ultimo_pendente = {ultimo_pendente}")
    # print(f"Candidatos recebidos: {[t.id for t in candidatos]}")
    # # ===========================================

    alertas = []
    selecionados = []
    substituto_sugerido_id = None
    disponiveis = candidatos.copy()

    # Função auxiliar para pontuação
    def pontuar(lista):
        for t in lista:
            t.pontuacao = _calcular_pontuacao(t, data, ultimo_pendente)
            print(f"  Tec {t.id}: pontuação = {t.pontuacao}")
        lista.sort(key=lambda x: x.pontuacao, reverse=True)

    # 1. Processar técnicos reservados (prioridade)
    anchor_team_id = None
    reservados_ok = []
    if tecnicos_reservados:
        for tid in tecnicos_reservados:
            tech = next((t for t in disponiveis if t.id == tid), None)
            if tech:
                selecionados.append(tech)
                disponiveis.remove(tech)
                reservados_ok.append(tech)
            else:
                alertas.append(
                    f"Técnico reservado (ID {tid}) não disponível para {_format_date_br(data)} {tipo}."
                )
        if reservados_ok:
            anchor_team_id = reservados_ok[0].equipe_id

    # 2. Se ainda não temos equipe âncora, escolher o melhor técnico disponível
    if not anchor_team_id and disponiveis:
        pontuar(disponiveis)
        primeiro = disponiveis.pop(0)
        selecionados.append(primeiro)
        anchor_team_id = primeiro.equipe_id

    # 3. Restringir disponíveis apenas à equipe âncora
    disponiveis_mesma_equipe = [
        t for t in disponiveis if t.equipe_id == anchor_team_id
    ]

    # 4. Completar com mais técnicos da mesma equipe (até 2)
    while len(selecionados) < 2 and disponiveis_mesma_equipe:
        pontuar(disponiveis_mesma_equipe)
        selecionados.append(disponiveis_mesma_equipe.pop(0))
        disponiveis.remove(selecionados[-1])

    # 5. Alerta se não atingiu 2 técnicos
    if len(selecionados) < 2:
        restantes = [t for t in disponiveis if t not in selecionados]
        if restantes:
            pontuar(restantes)
            substituto_sugerido_id = restantes[0].id
            alertas.append(
                f"Sugestão de substituto para {_format_date_br(data)}: {restantes[0].nome}."
            )
        else:
            alertas.append(
                f"Nenhum substituto disponível para {_format_date_br(data)}."
            )

    # print(f"  -> Selecionados finais: {[t.id for t in selecionados]}")
    # print(f"  -> Alertas gerados: {alertas}")
    return [t.id for t in selecionados], alertas, substituto_sugerido_id


def _ausencia_cobre_todo_periodo(supervisor_id, inicio, fim):
    """Retorna True se o supervisor tem uma ausência que cobre todo o intervalo [inicio, fim]."""
    return db.session.query(
        Ausencia.query.filter(
            Ausencia.supervisor_id == supervisor_id,
            Ausencia.inicio <= inicio,
            Ausencia.fim >= fim,
        ).exists()
    ).scalar()


def _dias_ausencia_no_periodo(supervisor_id, inicio, fim):
    """Retorna lista de datas (date) em que o supervisor está ausente dentro do intervalo [inicio, fim]."""
    dias_ausentes = []
    ausencias = Ausencia.query.filter(
        Ausencia.supervisor_id == supervisor_id,
        Ausencia.inicio <= fim,
        Ausencia.fim >= inicio,
    ).all()
    for aus in ausencias:
        range_inicio = max(aus.inicio, inicio)
        range_fim = min(aus.fim, fim)
        delta = (range_fim - range_inicio).days
        for i in range(delta + 1):
            dias_ausentes.append(range_inicio + timedelta(days=i))
    return sorted(set(dias_ausentes))


def _obter_ultimo_rodizio():
    """
    Retorna o ID da última equipe usada no rodízio de substituição da equipe noturna.
    Se não houver registros, retorna None.
    """
    ultimo = RodizioEq.query.order_by(RodizioEq.data_plantao.desc()).first()
    return ultimo.equipe_id if ultimo else None


def _registrar_rodizio(data_plantao, equipe_id):
    """
    Registra uma substituição de rodízio para a data do plantão.
    Como a data é única, usa merge para evitar duplicidade.
    """
    registro = RodizioEq(data_plantao=data_plantao, equipe_id=equipe_id)
    db.session.merge(registro)  # merge para evitar duplicidade
    db.session.commit()


def _selecionar_eq_rodizio(data, ultima_eq_id=None):
    """
    Seleciona a próxima equipe duplada para substituir a equipe noturna no rodízio.
    Retorna o ID da equipe selecionada, ou None se nenhuma equipe estiver disponível.
    """
    # 1. Buscar equipes ativas
    equipes = Equipe.query.filter_by(ativo=True).all()

    # 2. Filtrar: excluir noturna e manter equipes dupladas com técnicos disponíveis
    candidatas = []
    for eq in equipes:
        if eq.numero == 2:  # equipe noturna
            continue
        tecnicos_ativos = [
            t for t in eq.tecnicos if t.ativo and t.pode_plantao
        ]
        if len(tecnicos_ativos) >= 1:
            candidatas.append(eq)

    if not candidatas:
        return None

    # 3. Ordenar por número
    candidatas.sort(key=lambda e: e.numero)

    # 4. Determinar índice de início a partir da última equipe usada
    if ultima_eq_id is not None:
        ultimo_id = ultima_eq_id
    else:
        ultimo_id = _obter_ultimo_rodizio()

    inicio = 0
    if ultimo_id:
        for i, eq in enumerate(candidatas):
            if eq.id == ultimo_id:
                inicio = (i + 1) % len(candidatas)
                break

    # 5. Percorrer circularmente até encontrar uma equipe disponível
    for i in range(len(candidatas)):
        idx = (inicio + i) % len(candidatas)
        eq_candidata = candidatas[idx]

        # Verificar disponibilidade
        disponivel = True
        for tecnico in eq_candidata.tecnicos:
            if not tecnico.ativo:
                disponivel = False
                break
            if not _disponivel_periodo(
                tecnico_id=tecnico.id, inicio=data, fim=data
            ):
                disponivel = False
                break
            if _em_conflito(tecnico_id=tecnico.id, inicio=data, fim=data, tipo="P2"):
                disponivel = False
                break

        if disponivel:
            return eq_candidata.id

    return None  # nenhuma equipe disponível
