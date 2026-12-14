from datetime import datetime, timedelta, date
from flask import Blueprint, jsonify
from models import (
    Ausencia,
    db,
    Equipe,
    Plantao,
    PlantaoSupervisor,
    RodizioEq,
    Supervisor,
    Tecnico,
)
from routes.plantoes_utils import (
    _ausencia_cobre_todo_periodo,
    _calcular_pontuacao,
    _dias_ausencia_no_periodo,
    _disponivel_periodo,
    _em_conflito,
    _obter_ultimo_rodizio,
    _registrar_rodizio,
    _selecionar_eq_rodizio,
)
from routes.supervisores import _supervisor_disponivel
from routes.utils import _format_date_br
from sqlalchemy import and_

dashboard_bp = Blueprint("dashboard", __name__)

# ────────────────────────────────────────────────────────────────────────────────
# Funções auxiliares (reaproveitadas e adaptadas)
# ────────────────────────────────────────────────────────────────────────────────


def _tecnico_disponivel_agora(tecnico: Tecnico, momento: datetime) -> bool:
    """
    Verifica se o técnico está disponível no momento 'momento'.
    Condições:
    1. Técnico ativo e pode_plantao == True
    2. Não possui ausência no dia (considera data do momento)
    3. Horário atual está dentro do intervalo [horario_inicio, horario_fim] (tratando turno noturno)
    """
    if not tecnico.ativo:
        return False

    # Verifica ausência na data do momento
    hoje = momento.date()
    tem_ausencia = db.session.query(
        Ausencia.query.filter(
            Ausencia.tecnico_id == tecnico.id,
            Ausencia.inicio <= hoje,
            Ausencia.fim >= hoje,
        ).exists()
    ).scalar()
    if tem_ausencia:
        return False

    # Verificação de horário
    try:
        inicio_str = tecnico.horario_inicio or "00:00"
        fim_str = tecnico.horario_fim or "23:59"
        hora_atual = momento.hour * 60 + momento.minute
        inicio = int(inicio_str[:2]) * 60 + int(inicio_str[3:])
        fim = int(fim_str[:2]) * 60 + int(fim_str[3:])

        if fim < inicio:  # turno que cruza meia-noite
            return hora_atual >= inicio or hora_atual <= fim
        else:
            return inicio <= hora_atual <= fim
    except Exception:
        return False


def _alertas_tecnico_ausente_no_plantao():
    """Retorna lista de alertas para técnicos escalados que estarão ausentes no dia do plantão,
    já incluindo sugestão de substituto (se houver)."""
    alertas = []
    hoje = date.today()
    plantoes_futuros = Plantao.query.filter(Plantao.data >= hoje).all()
    for plantao in plantoes_futuros:
        for pt in plantao.tecnicos:
            tecnico = pt.tecnico
            # Verifica se o técnico está ausente no dia do plantão
            ausencia_no_dia = db.session.query(
                Ausencia.query.filter(
                    Ausencia.tecnico_id == tecnico.id,
                    Ausencia.inicio <= plantao.data,
                    Ausencia.fim >= plantao.data,
                ).exists()
            ).scalar()
            if ausencia_no_dia:
                if tecnico.equipe_id is not None:
                    equipe = Equipe.query.get(tecnico.equipe_id)
                    num_eq = equipe.numero if equipe else "?"
                else:
                    num_eq = "?"
                substituto_nome = _sugerir_substituto_para_plantao(plantao)
                if substituto_nome:
                    mensagem = (
                        f"Equipe {num_eq} precisa de substituto para o plantão do dia {_format_date_br(plantao.data)} "
                        f"(técnico {tecnico.nome} ausente). Sugestão: {substituto_nome}."
                    )
                else:
                    mensagem = (
                        f"Equipe {num_eq} precisa de substituto para o plantão do dia {_format_date_br(plantao.data)} "
                        f"(técnico {tecnico.nome} ausente), mas não há substituto disponível."
                    )
                alertas.append(
                    {
                        "tipo": "substituto_necessario",
                        "mensagem": mensagem,
                        "dados": {
                            "data": _format_date_br(plantao.data),
                            "equipe_id": tecnico.equipe_id,
                            "tecnico_ausente_id": tecnico.id,
                            "sugestao_substituto": substituto_nome,
                        },
                    }
                )
    return alertas


def _sugerir_substituto_para_plantao(plantao):
    data_plantao = plantao.data
    inicio = data_plantao
    fim = data_plantao + timedelta(days=1)

    alocados_ids = plantao.get_tecnicos_ids()
    candidatos = []

    tecnicos = Tecnico.query.filter_by(ativo=True, pode_plantao=True).all()
    for t in tecnicos:
        if t.id in alocados_ids:
            continue
        if not _disponivel_periodo(tecnico_id=t.id, inicio=inicio, fim=fim):
            continue
        if _em_conflito(t.id, inicio, fim, plantao_atual_id=plantao.id):
            continue
        candidatos.append(t)

    if not candidatos:
        return None

    for t in candidatos:
        t.pontuacao = _calcular_pontuacao(
            t, data_plantao, ultimo_pendente=None
        )
    candidatos.sort(key=lambda x: x.pontuacao, reverse=True)
    return candidatos[0].nome


# ────────────────────────────────────────────────────────────────────────────────
# Endpoints
# ────────────────────────────────────────────────────────────────────────────────


@dashboard_bp.route("/dashboard/stats", methods=["GET"])
def dashboard_stats():
    """
    Retorna contagens principais do dashboard.
    ---
    tags:
      - Dashboard
    responses:
      200:
        description: Estatísticas consolidadas
        schema:
          type: object
          properties:
            supervisores_disponiveis:
              type: integer
              description: Número de supervisores ativos e sem ausência hoje
            equipes_disponiveis:
              type: integer
              description: Número de equipes ativas
            tecnicos_disponiveis:
              type: integer
              description: Número de técnicos disponíveis no momento (ativo, sem ausência, dentro do horário)
            plantoes_hoje_count:
              type: integer
              description: Quantos plantões (técnicos + supervisores) ocorrem hoje
    """
    agora = datetime.now()
    # Supervisores disponíveis hoje
    supervisores_ativos = Supervisor.query.filter_by(ativo=True).all()
    sup_disponiveis = sum(
        1 for s in supervisores_ativos if _supervisor_disponivel(s.id)
    )  # função já existe em supervisores.py
    # Equipes ativas
    equipes_ativas = Equipe.query.filter_by(ativo=True).count()
    # Técnicos disponíveis agora
    tecnicos_todos = Tecnico.query.filter_by(ativo=True).all()
    tec_agora = sum(
        1 for t in tecnicos_todos if _tecnico_disponivel_agora(t, agora)
    )
    # Plantões de hoje
    hoje = date.today()
    plantoes_tecnicos = Plantao.query.filter(Plantao.data == hoje).count()
    plantoes_supervisor = PlantaoSupervisor.query.filter(
        and_(
            PlantaoSupervisor.data_inicio <= hoje,
            PlantaoSupervisor.data_fim >= hoje,
        )
    ).count()
    total_plantoes_hoje = plantoes_tecnicos + plantoes_supervisor

    return jsonify(
        {
            "supervisores_disponiveis": sup_disponiveis,
            "equipes_disponiveis": equipes_ativas,
            "tecnicos_disponiveis": tec_agora,
            "plantoes_hoje_count": total_plantoes_hoje,
        }
    )


@dashboard_bp.route("/dashboard/plantoes-hoje", methods=["GET"])
def plantoes_hoje():
    """
    Lista todos os plantões que ocorrem no dia atual.
    ---
    tags:
      - Dashboard
    responses:
      200:
        description: Lista de plantões de hoje
        schema:
          type: array
          items:
            type: object
            properties:
              id:
                type: string
              tipo:
                type: string
                enum: [P1, P2, Supervisor]
              data:
                type: string
                format: date
                description: Data do plantão técnico
              equipe_id:
                type: integer
                description: ID da equipe do plantão técnico
              tecnicos_nomes:
                type: array
                description: Nomes dos técnicos alocados no plantão técnico
                items:
                  type: string
              status:
                type: string
                description: Status do plantão técnico
              gerado_automaticamente:
                type: boolean
                description: Indica se o plantão foi gerado automaticamente
              data_inicio:
                type: string
                format: date
                description: Data de início do plantão de supervisor
              data_fim:
                type: string
                format: date
                description: Data de fim do plantão de supervisor
              supervisor_nome:
                type: string
                description: Nome do supervisor alocado
    """
    hoje = date.today()
    # Plantões técnicos
    tecnicos_hoje = Plantao.query.filter(Plantao.data == hoje).all()
    # Plantões de supervisor
    super_hoje = PlantaoSupervisor.query.filter(
        and_(
            PlantaoSupervisor.data_inicio <= hoje,
            PlantaoSupervisor.data_fim >= hoje,
        )
    ).all()

    resultado = []
    for p in tecnicos_hoje:
        tecnicos_nomes = []
        for pt in p.tecnicos:
            if pt.tecnico:
                tecnicos_nomes.append(pt.tecnico.nome)
        resultado.append(
            {
                "id": p.id,
                "tipo": p.tipo,
                "data": _format_date_br(p.data),
                "equipe_id": p.equipe_id,
                "tecnicos_nomes": tecnicos_nomes,
                "status": p.status,
                "gerado_automaticamente": p.gerado_automaticamente,
            }
        )
    for ps in super_hoje:
        supervisor_nome = None
        if ps.supervisor:
            supervisor_nome = ps.supervisor.nome
        resultado.append(
            {
                "id": ps.id,
                "tipo": "Supervisor",
                "data_inicio": _format_date_br(ps.data_inicio),
                "data_fim": _format_date_br(ps.data_fim),
                "supervisor_nome": supervisor_nome,
                "gerado_automaticamente": ps.gerado_automaticamente,
            }
        )
    return jsonify(resultado)


@dashboard_bp.route("/dashboard/tecnicos-agora", methods=["GET"])
def tecnicos_agora():
    """
    Lista os técnicos disponíveis no momento atual.
    ---
    tags:
      - Dashboard
    responses:
      200:
        description: Lista de técnicos com seus dados e disponibilidade
        schema:
          type: array
          items:
            type: object
            properties:
              id:
                type: integer
              nome:
                type: string
              equipe_id:
                type: integer
              equipe_numero:
                type: integer
              horario_inicio:
                type: string
              horario_fim:
                type: string
    """
    agora = datetime.now()
    tecnicos_todos = Tecnico.query.filter_by(ativo=True).all()
    disponiveis = []
    for t in tecnicos_todos:
        if _tecnico_disponivel_agora(t, agora):
            if t.equipe_id is not None:
                equipe = Equipe.query.get(t.equipe_id)
                equipe_numero = equipe.numero if equipe else None
            else:
                equipe_numero = None
            disponiveis.append(
                {
                    "id": t.id,
                    "nome": t.nome,
                    "equipe_id": t.equipe_id,
                    "equipe_numero": equipe_numero,
                    "horario_inicio": t.horario_inicio,
                    "horario_fim": t.horario_fim,
                }
            )
    return jsonify(disponiveis)


@dashboard_bp.route("/dashboard/proximos-plantoes", methods=["GET"])
def proximos_plantoes():
    """
    Retorna todos os plantões do mês atual (a partir do primeiro dia do mês corrente até o último),
    ordenados por data mais próxima.
    ---
    tags:
      - Dashboard
    responses:
      200:
        description: Lista de plantões do mês
        schema:
          type: array
          items:
            type: object
            properties:
              id:
                type: string
              tipo:
                type: string
                enum: [P1, P2, Supervisor]
              data:
                type: string
                format: date
                description: Data do plantão técnico
              equipe_id:
                type: integer
                description: ID da equipe do plantão técnico
              tecnicos_nomes:
                type: array
                description: Nomes dos técnicos alocados no plantão técnico
                items:
                  type: string
              status:
                type: string
                description: Status do plantão técnico
              gerado_automaticamente:
                type: boolean
                description: Indica se o plantão foi gerado automaticamente
              data_inicio:
                type: string
                format: date
                description: Data de início do plantão de supervisor
              data_fim:
                type: string
                format: date
                description: Data de fim do plantão de supervisor
              supervisor_nome:
                type: string
                description: Nome do supervisor alocado
    """
    hoje = date.today()
    # Primeiro dia do mês corrente
    primeiro_dia = date(hoje.year, hoje.month, 1)
    # Último dia do mês corrente
    if hoje.month == 12:
        ultimo_dia = date(hoje.year + 1, 1, 1) - timedelta(days=1)
    else:
        ultimo_dia = date(hoje.year, hoje.month + 1, 1) - timedelta(days=1)

    # Plantões técnicos no intervalo
    tecnicos_mes = (
        Plantao.query.filter(
            Plantao.data >= primeiro_dia, Plantao.data <= ultimo_dia
        )
        .order_by(Plantao.data.asc())
        .all()
    )

    # Plantões supervisor cujo início esteja no mês
    super_mes = (
        PlantaoSupervisor.query.filter(
            PlantaoSupervisor.data_inicio >= primeiro_dia,
            PlantaoSupervisor.data_inicio <= ultimo_dia,
        )
        .order_by(PlantaoSupervisor.data_inicio.asc())
        .all()
    )

    resultado = []
    for p in tecnicos_mes:
        tecnicos_nomes = []
        for pt in p.tecnicos:
            if pt.tecnico:
                tecnicos_nomes.append(pt.tecnico.nome)
        resultado.append(
            {
                "id": p.id,
                "tipo": p.tipo,
                "data": p.data.isoformat(),
                "equipe_id": p.equipe_id,
                "tecnicos_nomes": tecnicos_nomes,
                "status": p.status,
                "gerado_automaticamente": p.gerado_automaticamente,
            }
        )
    for ps in super_mes:
        supervisor_nome = None
        if ps.supervisor:
            supervisor_nome = ps.supervisor.nome
        resultado.append(
            {
                "id": ps.id,
                "tipo": "Supervisor",
                "data_inicio": ps.data_inicio.isoformat(),
                "data_fim": ps.data_fim.isoformat(),
                "supervisor_nome": supervisor_nome,
                "gerado_automaticamente": ps.gerado_automaticamente,
            }
        )
    # Ordenação final (por data ou data_inicio)
    resultado.sort(key=lambda x: x.get("data") or x.get("data_inicio"))
    return jsonify(resultado)


@dashboard_bp.route("/dashboard/alertas", methods=["GET"])
def alertas():
    """
    Gera alertas ativos no momento.
    ---
    tags:
      - Dashboard
    responses:
      200:
        description: Lista de alertas
        schema:
          type: array
          items:
            type: object
            properties:
              tipo:
                type: string
              mensagem:
                type: string
              dados:
                type: object
                description: Dados adicionais do alerta
    """
    hoje = date.today()
    alertas_lista = []

    # 1. Técnicos ausentes hoje
    ausencias_tecnicos = Ausencia.query.filter(
        Ausencia.tecnico_id != None,
        Ausencia.inicio <= hoje,
        Ausencia.fim >= hoje,
    ).all()
    for aus in ausencias_tecnicos:
        tecnico = Tecnico.query.get(aus.tecnico_id)
        if tecnico:
            if tecnico.equipe_id is not None:
                equipe = Equipe.query.get(tecnico.equipe_id)
                num_eq = equipe.numero if equipe else "?"
            else:
                num_eq = "?"
            alertas_lista.append(
                {
                    "tipo": "tecnico_ausente",
                    "mensagem": f"Técnico <strong>{tecnico.nome}</strong> da equipe {num_eq} está ausente até <strong>{_format_date_br(aus.fim)}</strong>",
                    "dados": {
                        "tecnico_id": tecnico.id,
                        "tecnico_nome": tecnico.nome,
                        "equipe_numero": num_eq,
                        "data_fim": _format_date_br(aus.fim),
                        "motivo": aus.motivo,
                    },
                }
            )

    # 2. Supervisores ausentes hoje
    ausencias_supervisores = Ausencia.query.filter(
        Ausencia.supervisor_id != None,
        Ausencia.inicio <= hoje,
        Ausencia.fim >= hoje,
    ).all()
    for aus in ausencias_supervisores:
        supervisor = Supervisor.query.get(aus.supervisor_id)
        if supervisor:
            alertas_lista.append(
                {
                    "tipo": "supervisor_ausente",
                    "mensagem": f"Supervisor <strong>{supervisor.nome}</strong> está ausente até <strong>{_format_date_br(aus.fim)}</strong>",
                    "dados": {
                        "supervisor_id": supervisor.id,
                        "supervisor_nome": supervisor.nome,
                        "data_fim": _format_date_br(aus.fim),
                        "motivo": aus.motivo,
                    },
                }
            )

    # 3. Equipes que precisam de substituto (técnico escalado mas ausente no dia do plantão)
    alertas_lista.extend(_alertas_tecnico_ausente_no_plantao())

    # 4. Plantões futuros com menos de 2 técnicos (desfalcados)
    hoje = date.today()
    plantoes_futuros = Plantao.query.filter(Plantao.data >= hoje).all()
    for p in plantoes_futuros:
        qtd_tecnicos = len(p.get_tecnicos_ids())
        if qtd_tecnicos < 2:
            substituto = _sugerir_substituto_para_plantao(p)
            if substituto:
                mensagem = (
                    f"Plantão do dia <strong>{_format_date_br(p.data)}</strong> ({p.tipo}) possui apenas <strong>{qtd_tecnicos}</strong> técnico(s). "
                    f"Sugestão de substituto: <strong>{substituto}</strong>."
                )
            else:
                mensagem = (
                    f"Plantão do dia <strong>{_format_date_br(p.data)}</strong> ({p.tipo}) possui apenas </strong>{qtd_tecnicos}<strong> técnico(s) "
                    f"e não há substituto disponível."
                )
            alertas_lista.append(
                {
                    "tipo": "plantao_desfalcado",
                    "mensagem": mensagem,
                    "dados": {
                        "plantao_id": p.id,
                        "data": _format_date_br(p.data),
                        "tipo": p.tipo,
                        "quantidade_tecnicos": qtd_tecnicos,
                        "sugestao_substituto": substituto,
                    },
                }
            )

    plantoes_supervisor_futuros = PlantaoSupervisor.query.filter(
        PlantaoSupervisor.data_inicio >= hoje
    ).all()
    for ps in plantoes_supervisor_futuros:
        supervisor = Supervisor.query.get(ps.supervisor_id)
        if not supervisor:
            continue
        if _ausencia_cobre_todo_periodo(
            supervisor.id, ps.data_inicio, ps.data_fim
        ):
            continue
        dias_ausencia = _dias_ausencia_no_periodo(
            supervisor.id, ps.data_inicio, ps.data_fim
        )
        if dias_ausencia:
            dias_str = ", ".join(d.isoformat() for d in dias_ausencia)
            alertas_lista.append(
                {
                    "tipo": "supervisor_ausencia_parcial",
                    "mensagem": f"Supervisor <strong>{supervisor.nome}</strong> está ausente nos dias <strong>{dias_str}</strong> durante o plantão de <strong>{_format_date_br(ps.data_inicio)} a {_format_date_br(ps.data_fim)}</strong>. Necessário substituição nesses dias.",
                    "dados": {
                        "plantao_supervisor_id": ps.id,
                        "supervisor_id": supervisor.id,
                        "supervisor_nome": supervisor.nome,
                        "data_inicio": _format_date_br(ps.data_inicio),
                        "data_fim": _format_date_br(ps.data_fim),
                        "dias_ausencia": [
                            _format_date_br(d) for d in dias_ausencia
                        ],
                    },
                }
            )

    # 5. Rodízio plantão equipe noturna
    hoje = date.today()
    plantao_p1_futuros = (
        Plantao.query.filter(Plantao.data >= hoje, Plantao.tipo == "P1")
        .order_by(Plantao.data.asc())
        .all()
    )

    ultima_eq_id = _obter_ultimo_rodizio()

    for pn in plantao_p1_futuros:
        if pn.equipe_id:
            equipe = Equipe.query.get(pn.equipe_id)
            if equipe and equipe.numero == 2:
                registro_existente = RodizioEq.query.filter_by(
                    data_plantao=pn.data
                ).first()
                if registro_existente:
                    eq_sugerida_id = registro_existente.equipe_id
                    eq_sugerida = Equipe.query.get(eq_sugerida_id)
                    nomes_tecnicos = [
                        t.nome for t in eq_sugerida.tecnicos if t.ativo
                    ]
                    nomes_str = (
                        ", ".join(nomes_tecnicos)
                        if nomes_tecnicos
                        else f"Equipe {eq_sugerida.numero}"
                    )
                    mensagem = (
                        f"A equipe noturna foi escalada para o plantão do dia <strong>{_format_date_br(pn.data)}</strong>. "
                        f"Sugestão de rodízio: Equipe <strong>{eq_sugerida.numero}: {nomes_str}</strong>."
                    )
                    dados_extra = {
                        "sugestao_eq_numero": eq_sugerida.numero,
                    }
                    ultima_eq_id = eq_sugerida.id
                else:
                    eq_sugerida_id = _selecionar_eq_rodizio(
                        pn.data, ultima_eq_id
                    )
                    if eq_sugerida_id:
                        _registrar_rodizio(pn.data, eq_sugerida_id)
                        eq_sugerida = Equipe.query.get(eq_sugerida_id)
                        nomes_tecnicos = [
                            t.nome for t in eq_sugerida.tecnicos if t.ativo
                        ]
                        nomes_str = (
                            ", ".join(nomes_tecnicos)
                            if nomes_tecnicos
                            else f"Equipe {eq_sugerida.numero}"
                        )
                        mensagem = (
                            f"A equipe noturna foi escalada para o plantão do dia <strong>{_format_date_br(pn.data)}</strong>. "
                            f"Sugestão de rodízio: Equipe <strong>{eq_sugerida.numero}: {nomes_str}</strong>."
                        )
                        dados_extra = {
                            "sugestao_eq_numero": eq_sugerida.numero,
                        }
                        ultima_eq_id = eq_sugerida.id
                    else:
                        mensagem = f"A equipe noturna foi escalada para o plantão do dia <strong>{_format_date_br(pn.data)}</strong>, mas não há equipe duplada disponível para rodízio. Escolha manualmente."
                    dados_extra = {}

                alertas_lista.append(
                    {
                        "tipo": "rodizio_noturno",
                        "mensagem": mensagem,
                        "dados": {
                            "plantao_id": pn.id,
                            "data": _format_date_br(pn.data),
                            "equipe_id": equipe.id,
                            "equipe_numero": equipe.numero,
                            **dados_extra,
                        },
                    }
                )

    return jsonify(alertas_lista)
