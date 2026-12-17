from datetime import date, datetime, timedelta
from flask import Blueprint, request, jsonify
from models import (
    db,
    Equipe,
    Plantao,
    PlantaoSupervisor,
    PlantaoTecnico,
    RodizioEq,
    Supervisor,
    Tecnico,
)
from routes.plantoes_utils import (
    _ausencia_cobre_todo_periodo,
    _calcular_pontuacao,
    _dias_ausencia_no_periodo,
    _dias_no_intervalo,
    _disponivel_periodo,
    _em_conflito,
    _obter_ultimo_rodizio,
    _registrar_rodizio,
    _selecionar_eq_rodizio,
    _selecionar_tecnicos_plantao,
)
from routes.utils import _format_date_br, _obter_feriados
from sqlalchemy import false, func, literal, null, union_all
from sqlalchemy.orm import joinedload
import calendar

plantoes_bp = Blueprint("plantoes", __name__)

# Horários fixos (constantes)
P1_INICIO_HORA = "18:00"
P1_FIM_HORA = "18:00"
P2_INICIO_HORA = "08:00"
P2_FIM_HORA = "08:00"
SUP_INICIO_HORA = "12:00"
SUP_FIM_HORA = "12:00"
PK_INICIO_HORA = "08:00"
PK_FIM_HORA = "18:00"


def _trocar_supervisor(ps, data):
    """Função auxiliar para trocar supervisor em plantão supervisor."""
    if (
        "supervisor_origem_id" not in data
        or "supervisor_destino_id" not in data
    ):
        return (
            jsonify(
                {
                    "error": "Campos obrigatórios: supervisor_origem_id, supervisor_destino_id"
                }
            ),
            400,
        )

    origem_id = data["supervisor_origem_id"]
    destino_id = data["supervisor_destino_id"]

    if origem_id == destino_id:
        return (
            jsonify({"error": "Supervisor origem e destino são o mesmo"}),
            400,
        )

    # Verifica se origem é o supervisor atual
    if ps.supervisor_id != origem_id:
        return (
            jsonify(
                {
                    "error": "Supervisor origem não é o supervisor atual do plantão"
                }
            ),
            400,
        )

    # Valida destino
    destino = Supervisor.query.get(destino_id)
    if not destino or not destino.ativo:
        return (
            jsonify({"error": "Supervisor destino inválido ou inativo"}),
            400,
        )

    # Verifica se destino tem ausência que cobre todo o período
    if _ausencia_cobre_todo_periodo(destino_id, ps.data_inicio, ps.data_fim):
        return (
            jsonify(
                {
                    "error": "Supervisor destino está ausente em todo o período do plantão"
                }
            ),
            409,
        )

    # Verifica conflito: supervisor destino já escalado em outro plantão supervisor com período sobreposto
    conflito = PlantaoSupervisor.query.filter(
        PlantaoSupervisor.id != ps.id,
        PlantaoSupervisor.supervisor_id == destino_id,
        PlantaoSupervisor.data_inicio <= ps.data_fim,
        PlantaoSupervisor.data_fim >= ps.data_inicio,
    ).first()
    if conflito:
        return (
            jsonify(
                {
                    "error": f"Supervisor destino já está escalado em outro plantão de {conflito.data_inicio} a {conflito.data_fim}"
                }
            ),
            409,
        )

    # Realiza troca
    ps.supervisor_id = destino_id
    ps.status = "trocado"
    ps.gerado_automaticamente = False
    db.session.commit()

    # Alerta se houver ausência parcial
    dias_ausencia = _dias_ausencia_no_periodo(
        destino_id, ps.data_inicio, ps.data_fim
    )
    mensagem = f"Supervisor {origem_id} substituído por {destino_id} no plantão de {ps.data_inicio} a {ps.data_fim}"
    if dias_ausencia:
        dias_str = ", ".join(_format_date_br(d) for d in dias_ausencia)
        mensagem += (
            f" (Atenção: supervisor destino está ausente nos dias {dias_str})"
        )

    return (
        jsonify(
            {
                "message": mensagem,
                "plantao_id": ps.id,
                "novo_supervisor_id": ps.supervisor_id,
                "status": ps.status,
            }
        ),
        200,
    )


def _criar_pk_e_fc(
    d, todos_tecnicos_ativos, alertas, ultimo_pendente, data_inicio_mes, feriados=None
):
    """
    Cria PK (sábado) + FC (segunda da mesma semana) para a semana do sábado `d`.

    Regras aplicadas (MVP):
      - Eq 2 (noturna) é excluída do ciclo PK/FC (itens 2.5.a, 3.10).
      - Técnicos em P1 no mesmo sábado são excluídos (P1 tem prioridade, item 3.11).
      - Seleção técnica via _selecionar_tecnicos_plantao (prioridade por
        _calcular_pontuacao — item 3.3).
      - PK: 08:00–18:00 com 1h30 almoço (item 3.6) -> anotado como tipo "PK"
        na data do sábado.
      - FC: segunda da mesma semana (d - 5 dias). Se cair fora do mês corrente,
        não é criada e um alerta é emitido (ver limitação abaixo).
      - Eq 2 nunca recebe FC (consequência de ser pulada).
    """
    existente_pk = Plantao.query.filter_by(data=d, tipo="PK").first()
    if existente_pk:
        fc_date = d - timedelta(days=5)
        if feriados is not None and fc_date.isoformat() in feriados:
            return
        if data_inicio_mes <= fc_date and fc_date >= date.today():
            if not Plantao.query.filter_by(data=fc_date, tipo="FC").first():
                alertas.append(
                    f"PK em {_format_date_br(d)} já existe, mas FC em "
                    f"{_format_date_br(fc_date)} não. Verifique manualmente."
                )
        return

    inicio = d
    fim = d + timedelta(days=1)

    candidatos = []
    for t in todos_tecnicos_ativos:
        # item 3.10: Eq 2 (noturna) fora do ciclo de PK/FC
        if t.equipe is not None and t.equipe.numero == 2:
            continue
        if not _disponivel_periodo(tecnico_id=t.id, inicio=inicio, fim=fim):
            continue
        # _em_conflito agora inclui PK/FC; P1 do mesmo sábado bloqueia PK
        if _em_conflito(t.id, inicio, fim, tipo="PK"):
            continue
        candidatos.append(t)

    if not candidatos:
        alertas.append(
            f"Nenhum técnico disponível para Pênalti em {_format_date_br(d)}."
        )
        return

    domingo_anterior = d - timedelta(days=6)
    plantao_p2 = Plantao.query.filter_by(data=domingo_anterior, tipo="P2").first()

    tecnicos_reservados = None
    if plantao_p2:
        ids_p2 = plantao_p2.get_tecnicos_ids()
        ids_candidatos = {t.id for t in candidatos}
        reservados_validos = [tid for tid in ids_p2 if tid in ids_candidatos]
        if reservados_validos:
            tecnicos_reservados = reservados_validos

    escolhidos_ids, alertas_local, _ = _selecionar_tecnicos_plantao(
        d,
        "PK",
        candidatos,
        {},
        tecnicos_reservados=tecnicos_reservados,
        ultimo_pendente=ultimo_pendente,
    )
    alertas.extend(alertas_local)

    if not escolhidos_ids:
        alertas.append(
            f"Pênalti não pôde ser alocado em {_format_date_br(d)}."
        )
        return

    # --- PK (sábado) ---
    pk = Plantao(data=d, tipo="PK", gerado_automaticamente=True)
    primeiro = Tecnico.query.get(escolhidos_ids[0])
    if primeiro and primeiro.equipe_id:
        pk.equipe_id = primeiro.equipe_id
    pk.set_tecnicos(escolhidos_ids)
    db.session.add(pk)

    # --- FC (segunda da mesma semana) ---
    fc_date = d - timedelta(days=5)
    hoje_local = date.today()
    
    if feriados is not None and fc_date.isoformat() in feriados:
        alertas.append(
            f"Folga Compensatória do Pênalti de {_format_date_br(d)} cairia em "
            f"{_format_date_br(fc_date)}, que é feriado (P2 já alocado). "
            f"FC não será persistida. Equipe do PK: {sorted(set(escolhidos_ids))}."
        )
    elif fc_date < data_inicio_mes:
        alertas.append(
            f"Folga Compensatória do Pênalti de {_format_date_br(d)} cai em "
            f"{_format_date_br(fc_date)}, fora do mês corrente. "
            f"Gere o mês anterior para incluir essa FC."
        )
    elif fc_date < hoje_local:
        existente_fc = Plantao.query.filter_by(data=fc_date, tipo="FC").first()
        if not existente_fc:
            alertas.append(
                f"Folga Compensatória do Pênalti de {_format_date_br(d)} cai em "
                f"{_format_date_br(fc_date)} (data passada) e não existe no banco. "
                f"Não será criada retroativamente - cadastre manualmente se necessário."
            )
        else:
            tecnicos_fc = set(existente_fc.get_tecnicos_ids())
            if set(escolhidos_ids) != tecnicos_fc:
                alertas.append(
                    f"Atenção: FC em {_format_date_br(fc_date)} tem técnicos "
                    f"{sorted(tecnicos_fc)}, mas PK tem {sorted(set(escolhidos_ids))}. "
                    f"Considere ajustar manualmente."
                )
    else:
        existente_fc = Plantao.query.filter_by(data=fc_date, tipo="FC").first()
        if existente_fc:
            alertas.append(
                f"Folga Compensatória em {_format_date_br(fc_date)} já existe; mantida a existente."
            )
        else:
            fc = Plantao(data=fc_date, tipo="FC", gerado_automaticamente=True)
            if primeiro and primeiro.equipe_id:
                fc.equipe_id = primeiro.equipe_id
            fc.set_tecnicos(escolhidos_ids)
            db.session.add(fc)

    # Registra o sábado como último plantão dos escolhidos
    # (PK é posterior à FC na mesma semana, então `d` é o marco correto)
    for tid in escolhidos_ids:
        ultimo_pendente[tid] = d


# ─── CRUD de plantões (unificado) ───────────


@plantoes_bp.route("/plantoes", methods=["GET"])
def listar_plantoes():
    """
    Retorna todos os plantões técnicos e de supervisores.
    ---
    summary: Lista plantões técnicos e de supervisores
    description: Retorna todos os plantões técnicos e de supervisores em uma lista unificada.
    tags:
      - Plantões
    parameters:
      - name: page
        in: query
        type: integer
        default: 1
        description: Número da página
      - name: per_page
        in: query
        type: integer
        default: 20
        description: Itens por página
      - name: tipo
        in: query
        type: string
        enum: [P1, P2, PK, FC,Supervisor]
        description: Filtra pelo tipo do plantão
      - name: data
        in: query
        type: string
        format: date
        description: Filtra plantões técnicos pela data exata (YYYY-MM-DD)
      - name: data_inicio
        in: query
        type: string
        format: date
        description: Filtra plantões de supervisor com data_início >= este valor
      - name: data_fim
        in: query
        type: string
        format: date
        description: Filtra plantões de supervisor com data_fim <= este valor
      - name: equipe_id
        in: query
        type: integer
        description: Filtra plantões técnicos pela equipe
      - name: supervisor_id
        in: query
        type: integer
        description: Filtra plantões de supervisor pelo supervisor
      - name: status
        in: query
        type: string
        enum: [agendado, realizado, trocado]
        description: Status do plantão
      - name: gerado_automaticamente
        in: query
        type: boolean
        description: Filtra por geração automática
    responses:
      200:
        description: Lista paginada de plantões
        schema:
          type: object
          properties:
            itens:
              type: array
              items:
                type: object
                properties:
                  id:
                    type: string
                    description: ID do plantão
                  tipo:
                    type: string
                    enum: [P1, P2, PK, FC, Supervisor]
                    description: Tipo do plantão
                  data:
                    type: string
                    format: date
                    description: Data do plantão técnico
                  equipe_id:
                    type: integer
                    description: ID da equipe do plantão técnico
                  status:
                    type: string
                    description: Status do plantão técnico
                  tecnicos_ids:
                    type: array
                    description: IDs dos técnicos alocados no plantão técnico
                    items:
                      type: integer
                  data_inicio:
                    type: string
                    format: date
                    description: Data de início do plantão de supervisor
                  data_fim:
                    type: string
                    format: date
                    description: Data de fim do plantão de supervisor
                  supervisor_id:
                    type: integer
                    description: ID do supervisor alocado
                  gerado_automaticamente:
                    type: boolean
                    description: Indica se o plantão foi gerado automaticamente
                  data_criacao:
                    type: string
                    format: date-time
                    description: Data de criação do plantão
            total:
              type: integer
              description: Total de plantões encontrados
            page:
              type: integer
              description: Página atual
            pages:
              type: integer
              description: Total de páginas
            per_page:
              type: integer
              description: Itens por página
    """
    # Paginação
    page = request.args.get("page", default=1, type=int)
    per_page = request.args.get("per_page", default=20, type=int)
    if page < 1:
        page = 1
    if per_page < 1:
        per_page = 20
    if per_page > 100:
        per_page = 100

    # Filtros
    tipo_param = request.args.getlist("tipo")  # <-- agora é uma lista
    status = request.args.get("status")
    gerado_auto = request.args.get("gerado_automaticamente")
    if gerado_auto is not None:
        gerado_auto = gerado_auto.lower() == "true"

    start_date_str = request.args.get("start_date") or request.args.get(
        "data_inicio"
    )
    if start_date_str == "":
        start_date_str = None
    end_date_str = request.args.get("end_date") or request.args.get("data_fim")
    if end_date_str == "":
        end_date_str = None
    start_date = None
    end_date = None
    if start_date_str:
        try:
            start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
        except ValueError:
            return (
                jsonify(
                    {
                        "error": "Formato de data inválido para 'start_date'. Use (YYYY-MM-DD)"
                    }
                ),
                400,
            )
    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
        except ValueError:
            return (
                jsonify(
                    {
                        "error": "Formato de data inválido para 'end_date'. Use (YYYY-MM-DD)"
                    }
                ),
                400,
            )

    query_tecnicos = db.session.query(
        Plantao.id.label("id"),
        Plantao.tipo.label("tipo"),
        Plantao.data.label("data"),
        null().label("data_inicio"),
        null().label("data_fim"),
        Plantao.equipe_id.label("equipe_id"),
        null().label("supervisor_id"),
        Plantao.status.label("status"),
        Plantao.gerado_automaticamente.label("gerado_automaticamente"),
    )

    # --- Filtro por tipo usando getlist ---
    if tipo_param:
        # Se o usuário pediu APENAS "Supervisor", anula os plantões técnicos
        if tipo_param == ["Supervisor"]:
            query_tecnicos = query_tecnicos.filter(false())
        else:
            # Pega da lista apenas os tipos válidos para técnicos
            tipos_validos = [
                t for t in tipo_param if t in ("P1", "P2", "PK", "FC")
            ]
            if tipos_validos:
                query_tecnicos = query_tecnicos.filter(
                    Plantao.tipo.in_(tipos_validos)
                )
            else:
                # Se não sobrar nenhum tipo técnico, não retorna nada
                query_tecnicos = query_tecnicos.filter(false())

    data_exata_str = request.args.get("data")
    if data_exata_str:
        try:
            data_exata = datetime.strptime(data_exata_str, "%Y-%m-%d").date()
            query_tecnicos = query_tecnicos.filter(Plantao.data == data_exata)
        except ValueError:
            return (
                jsonify(
                    {
                        "error": "Formato de data inválido para 'data'. Use (YYYY-MM-DD)"
                    }
                ),
                400,
            )
    else:
        if start_date:
            query_tecnicos = query_tecnicos.filter(Plantao.data >= start_date)
        if end_date:
            query_tecnicos = query_tecnicos.filter(Plantao.data <= end_date)

    equipe_id = request.args.get("equipe_id", type=int)
    if equipe_id is not None:
        query_tecnicos = query_tecnicos.filter(Plantao.equipe_id == equipe_id)
    if status:
        query_tecnicos = query_tecnicos.filter(Plantao.status == status)
    if gerado_auto is not None:
        query_tecnicos = query_tecnicos.filter(
            Plantao.gerado_automaticamente == gerado_auto
        )

    query_supervisores = db.session.query(
        PlantaoSupervisor.id.label("id"),
        literal("Supervisor").label("tipo"),
        null().label("data"),
        PlantaoSupervisor.data_inicio.label("data_inicio"),
        PlantaoSupervisor.data_fim.label("data_fim"),
        null().label("equipe_id"),
        PlantaoSupervisor.supervisor_id.label("supervisor_id"),
        PlantaoSupervisor.status.label("status"),
        PlantaoSupervisor.gerado_automaticamente.label(
            "gerado_automaticamente"
        ),
    )

    # Filtro para supervisores
    if tipo_param:
        # Se "Supervisor" não está na lista de tipos, anula os supervisores
        if "Supervisor" not in tipo_param:
            query_supervisores = query_supervisores.filter(false())
        # Caso contrário, não precisa filtrar pois já é o padrão

    if start_date and end_date:
        query_supervisores = query_supervisores.filter(
            PlantaoSupervisor.data_inicio <= end_date,
            PlantaoSupervisor.data_fim >= start_date,
        )
    elif start_date:
        query_supervisores = query_supervisores.filter(
            PlantaoSupervisor.data_fim >= start_date
        )
    elif end_date:
        query_supervisores = query_supervisores.filter(
            PlantaoSupervisor.data_inicio <= end_date
        )

    supervisor_id = request.args.get("supervisor_id", type=int)
    if supervisor_id is not None:
        query_supervisores = query_supervisores.filter(
            PlantaoSupervisor.supervisor_id == supervisor_id
        )
    if status:
        query_supervisores = query_supervisores.filter(
            PlantaoSupervisor.status == status
        )
    if gerado_auto is not None:
        query_supervisores = query_supervisores.filter(
            PlantaoSupervisor.gerado_automaticamente == gerado_auto
        )

    union_query = union_all(query_tecnicos, query_supervisores)
    subq = union_query.subquery()
    order_expr = func.coalesce(subq.c.data, subq.c.data_inicio)
    main_query = db.session.query(subq).order_by(order_expr.asc())

    total = db.session.query(func.count()).select_from(subq).scalar()

    offset = (page - 1) * per_page
    rows = main_query.offset(offset).limit(per_page).all()

    ids_tecnicos = [
        row.id for row in rows if row.tipo in ("P1", "P2", "PK", "FC")
    ]
    plantoes_cache = {}
    if ids_tecnicos:
        plantoes_carregados = (
            Plantao.query.options(
                joinedload(Plantao.tecnicos).joinedload(PlantaoTecnico.tecnico)
            )
            .filter(Plantao.id.in_(ids_tecnicos))
            .all()
        )
        plantoes_cache = {p.id: p for p in plantoes_carregados}

    items = []
    for row in rows:

        def safe_date(val):
            if not val:
                return None
            if isinstance(val, str):
                return val
            return val.isoformat()

        item = {
            "id": row.id,
            "tipo": row.tipo,
            "data": safe_date(row.data),
            "data_inicio": safe_date(row.data_inicio),
            "data_fim": safe_date(row.data_fim),
            "equipe_id": row.equipe_id,
            "supervisor_id": row.supervisor_id,
            "status": row.status,
            "gerado_automaticamente": row.gerado_automaticamente,
        }

        if row.tipo in ("P1", "P2", "PK", "FC"):
            plantao = plantoes_cache.get(row.id)
            if plantao:
                item["tecnicos_ids"] = plantao.get_tecnicos_ids()
                item["tecnicos"] = [
                    {
                        "id": pt.tecnico_id,
                        "nome": pt.tecnico.nome if pt.tecnico else None,
                    }
                    for pt in plantao.tecnicos
                ]
            else:
                item["tecnicos_ids"] = []
                item["tecnicos"] = []
        else:
            item["tecnicos_ids"] = []
            item["tecnicos"] = []
        items.append(item)

    return jsonify(
        {
            "itens": items,
            "total": total,
            "page": page,
            "pages": (total + per_page - 1) // per_page if total > 0 else 0,
            "per_page": per_page,
        }
    )


@plantoes_bp.route("/plantoes", methods=["POST"])
def criar_plantao():
    """
    Cria um plantão técnico ou de supervisor.
    ---
    summary: Cria plantão
    description: Cria um plantão técnico P1/P2 ou um plantão de supervisor. Para plantões técnicos, data e equipe_id são obrigatórios. Para plantões de supervisor, data_inicio, data_fim e supervisor_id são obrigatórios.
    tags:
      - Plantões
    consumes:
      - application/json
    produces:
      - application/json
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - tipo
          properties:
            tipo:
              type: string
              enum: [P1, P2, Supervisor]
              description: Tipo do plantão
            data:
              type: string
              format: date
              description: Data do plantão técnico P1 ou P2
            equipe_id:
              type: integer
              description: ID da equipe do plantão técnico. Pode ser substituído pela equipe do primeiro técnico alocado quando aplicável.
            tecnicos_ids:
              type: array
              description: IDs dos técnicos alocados no plantão técnico
              items:
                type: integer
            data_inicio:
              type: string
              format: date
              description: Data de início do plantão de supervisor
            data_fim:
              type: string
              format: date
              description: Data de fim do plantão de supervisor
            supervisor_id:
              type: integer
              description: ID do supervisor alocado
            gerado_automaticamente:
              type: boolean
              description: Indica se o plantão foi gerado automaticamente
    responses:
      201:
        description: Plantão criado com sucesso
        schema:
          type: object
          properties:
            id:
              type: string
              description: ID do plantão criado
            tipo:
              type: string
              enum: [P1, P2, Supervisor]
              description: Tipo do plantão
            data:
              type: string
              format: date
              description: Data do plantão técnico
            equipe_id:
              type: integer
              description: ID da equipe do plantão técnico
            status:
              type: string
              description: Status do plantão técnico
            gerado_automaticamente:
              type: boolean
              description: Indica se o plantão foi gerado automaticamente
            tecnicos_ids:
              type: array
              description: IDs dos técnicos alocados no plantão técnico
              items:
                type: integer
            data_inicio:
              type: string
              format: date
              description: Data de início do plantão de supervisor
            data_fim:
              type: string
              format: date
              description: Data de fim do plantão de supervisor
            supervisor_id:
              type: integer
              description: ID do supervisor alocado
      400:
        description: Dados inválidos, supervisor/equipe inativa ou campos obrigatórios ausentes
      409:
        description: Conflito de disponibilidade ou escala
    """
    data = request.json
    if not data or "tipo" not in data:
        return jsonify({"error": 'Campo "tipo" é obrigatório'}), 400

    tipo = data["tipo"]
    gerado_automaticamente = data.get("gerado_automaticamente", False)

    if tipo in ("P1", "P2", "PK", "FC"):
        # Valida campos para plantão técnico
        if "data" not in data or "equipe_id" not in data:
            return (
                jsonify(
                    {"error": 'Campos "data" e "equipe_id" são obrigatórios'}
                ),
                400,
            )
        try:
            dt = datetime.strptime(data["data"], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return (
                jsonify({"error": "Formato de data inválido (YYYY-MM-DD)"}),
                400,
            )

        # Verifica se a data corresponde ao dia correto da semana
        if gerado_automaticamente:
            if tipo == "P1" and dt.weekday() != 5:
                return (
                    jsonify({"error": "P1 deve ser alocado em um sábado"}),
                    400,
                )
            if tipo == "P2" and dt.weekday() != 6:
                return (
                    jsonify({"error": "P2 deve ser alocado em um domingo"}),
                    400,
                )
            if tipo == "PK" and dt.weekday() != 5:
                return (
                    jsonify(
                        {"error": "Pênalti deve ser alocado em um sábado"}
                    ),
                    400,
                )
            if tipo == "FC" and dt.weekday() != 0:
                return (
                    jsonify(
                        {
                            "error": "Folga Compensatória do Pênalti deve ser alocada em uma segunda"
                        }
                    ),
                    400,
                )

        inicio = dt
        fim = dt + timedelta(days=1)

        # Valida equipe
        equipe_id = data.get("equipe_id")
        if equipe_id is not None:
            equipe = Equipe.query.get(equipe_id)
            if not equipe or not equipe.ativo:
                return jsonify({"error": "Equipe inexistente ou inativa"}), 400

        # Cria plantão
        plantao = Plantao(
            data=dt,
            tipo=tipo,
            equipe_id=equipe_id,
            gerado_automaticamente=gerado_automaticamente,
        )

        # Se forem fornecidos técnicos, valida e aloca
        if "tecnicos_ids" in data:
            tec_ids = data["tecnicos_ids"]
            if not isinstance(tec_ids, list):
                return (
                    jsonify({"error": "Formato inválido para tecnicos_ids"}),
                    400,
                )
            for tid in tec_ids:
                tecnico = Tecnico.query.get(tid)
                if (
                    not tecnico
                    or not tecnico.ativo
                    or not tecnico.pode_plantao
                ):
                    return (
                        jsonify({"error": f"Técnico inválido (id {tid})"}),
                        400,
                    )
                if not _disponivel_periodo(
                    tecnico_id=tid, inicio=inicio, fim=fim
                ):
                    return (
                        jsonify(
                            {
                                "error": f"Técnico {tecnico.nome} não está disponível no período"
                            }
                        ),
                        409,
                    )
                if _em_conflito(
                    tecnico_id=tid, inicio=inicio, fim=fim, tipo=tipo
                ):
                    return (
                        jsonify(
                            {
                                "error": f"Técnico {tecnico.nome} já está escalado em outro plantão no período"
                            }
                        ),
                        409,
                    )
            plantao.set_tecnicos(tec_ids)

            if plantao.equipe_id is None and tec_ids:
                primeiro = Tecnico.query.get(tec_ids[0])
                if primeiro and primeiro.equipe_id:
                    plantao.equipe_id = primeiro.equipe_id

        db.session.add(plantao)
        db.session.commit()

        return (
            jsonify(
                {
                    "id": plantao.id,
                    "tipo": plantao.tipo,
                    "data": plantao.data.isoformat(),
                    "equipe_id": plantao.equipe_id,
                    "status": plantao.status,
                    "gerado_automaticamente": plantao.gerado_automaticamente,
                    "tecnicos_ids": plantao.get_tecnicos_ids(),
                }
            ),
            201,
        )

    elif tipo == "Supervisor":
        # Valida campos para plantão de supervisor
        if (
            "data_inicio" not in data
            or "data_fim" not in data
            or "supervisor_id" not in data
        ):
            return (
                jsonify(
                    {
                        "error": 'Campos "data_inicio", "data_fim" e "supervisor_id" são obrigatórios'
                    }
                ),
                400,
            )
        try:
            inicio = datetime.strptime(data["data_inicio"], "%Y-%m-%d").date()
            fim = datetime.strptime(data["data_fim"], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return (
                jsonify({"error": "Formato de data inválido (YYYY-MM-DD)"}),
                400,
            )

        if gerado_automaticamente:
            if inicio.weekday() != 5 or fim.weekday() != 5:
                return (
                    jsonify(
                        {
                            "error": "Plantão de supervisor deve começar e terminar em sábados"
                        }
                    ),
                    400,
                )
            if (fim - inicio).days != 7:
                return (
                    jsonify(
                        {
                            "error": "Plantão de supervisor deve durar exatamente 7 dias"
                        }
                    ),
                    400,
                )

        supervisor = Supervisor.query.get(data["supervisor_id"])
        if not supervisor or not supervisor.ativo:
            return jsonify({"error": "Supervisor inexistente ou inativo"}), 400

        ps = PlantaoSupervisor(
            data_inicio=inicio,
            data_fim=fim,
            supervisor_id=supervisor.id,
            gerado_automaticamente=gerado_automaticamente,
        )
        db.session.add(ps)
        db.session.commit()

        return (
            jsonify(
                {
                    "id": ps.id,
                    "tipo": "Supervisor",
                    "data_inicio": ps.data_inicio.isoformat(),
                    "data_fim": ps.data_fim.isoformat(),
                    "supervisor_id": ps.supervisor_id,
                    "gerado_automaticamente": ps.gerado_automaticamente,
                }
            ),
            201,
        )

    else:
        return jsonify({"error": f"Tipo de plantão desconhecido: {tipo}"}), 400


@plantoes_bp.route("/plantoes/<string:id>", methods=["GET"])
def obter_plantao(id):
    """
    Obtém um plantão pelo ID.
    ---
    summary: Obtém plantão por ID
    description: Retorna um plantão técnico ou de supervisor pelo ID informado.
    tags:
      - Plantões
    parameters:
      - name: id
        in: path
        type: string
        required: true
        description: ID do plantão
    responses:
      200:
        description: Dados do plantão
        schema:
          type: object
          properties:
            id:
              type: string
              description: ID do plantão
            tipo:
              type: string
              enum: [P1, P2, Supervisor]
              description: Tipo do plantão
            data:
              type: string
              format: date
              description: Data do plantão técnico
            equipe_id:
              type: integer
              description: ID da equipe do plantão técnico
            status:
              type: string
              description: Status do plantão técnico
            tecnicos_ids:
              type: array
              description: IDs dos técnicos alocados no plantão técnico
              items:
                type: integer
            data_inicio:
              type: string
              format: date
              description: Data de início do plantão de supervisor
            data_fim:
              type: string
              format: date
              description: Data de fim do plantão de supervisor
            supervisor_id:
              type: integer
              description: ID do supervisor alocado
            gerado_automaticamente:
              type: boolean
              description: Indica se o plantão foi gerado automaticamente
      404:
        description: Plantão não encontrado
    """
    # Procura nos dois modelos
    plantao = Plantao.query.get(id)
    if plantao:
        return jsonify(
            {
                "id": plantao.id,
                "tipo": plantao.tipo,
                "data": plantao.data.isoformat(),
                "equipe_id": plantao.equipe_id,
                "status": plantao.status,
                "gerado_automaticamente": plantao.gerado_automaticamente,
                "tecnicos_ids": plantao.get_tecnicos_ids(),
            }
        )
    sup = PlantaoSupervisor.query.get(id)
    if sup:
        return jsonify(
            {
                "id": sup.id,
                "tipo": "Supervisor",
                "data_inicio": sup.data_inicio.isoformat(),
                "data_fim": sup.data_fim.isoformat(),
                "supervisor_id": sup.supervisor_id,
                "gerado_automaticamente": sup.gerado_automaticamente,
            }
        )
    return jsonify({"error": "Plantão não encontrado"}), 404


@plantoes_bp.route("/plantoes/<string:id>", methods=["PUT"])
def atualizar_plantao(id):
    """
    Atualiza plantões técnicos ou de supervisor.
    ---
    summary: Atualiza plantão
    description: Atualiza campos permitidos de um plantão técnico ou de supervisor. Plantões técnicos aceitam data, status, equipe_id, tecnicos_ids e gerado_automaticamente. Plantões de supervisor aceitam data_inicio, data_fim, supervisor_id e gerado_automaticamente.
    tags:
      - Plantões
    consumes:
      - application/json
    produces:
      - application/json
    parameters:
      - name: id
        in: path
        type: string
        required: true
        description: ID do plantão
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            data:
              type: string
              format: date
              description: Nova data do plantão técnico P1 ou P2
            status:
              type: string
              enum: [agendado, realizado, trocado]
              description: Novo status do plantão técnico
            equipe_id:
              type: integer
              description: Novo ID da equipe do plantão técnico
            tecnicos_ids:
              type: array
              description: IDs dos técnicos alocados no plantão técnico
              items:
                type: integer
            supervisor_id:
              type: integer
              description: Novo ID do supervisor alocado no plantão de supervisor
            data_inicio:
              type: string
              format: date
              description: Nova data de início do plantão de supervisor
            data_fim:
              type: string
              format: date
              description: Nova data de fim do plantão de supervisor
            gerado_automaticamente:
              type: boolean
              description: Indica se o plantão deve permanecer marcado como gerado automaticamente
    responses:
      200:
        description: Plantão atualizado com sucesso
        schema:
          type: object
          properties:
            id:
              type: string
              description: ID do plantão
            tipo:
              type: string
              enum: [P1, P2, Supervisor]
              description: Tipo do plantão
            data:
              type: string
              format: date
              description: Data do plantão técnico
            equipe_id:
              type: integer
              description: ID da equipe do plantão técnico
            status:
              type: string
              description: Status do plantão técnico
            tecnicos_ids:
              type: array
              description: IDs dos técnicos alocados no plantão técnico
              items:
                type: integer
            data_inicio:
              type: string
              format: date
              description: Data de início do plantão de supervisor
            data_fim:
              type: string
              format: date
              description: Data de fim do plantão de supervisor
            supervisor_id:
              type: integer
              description: ID do supervisor alocado
            gerado_automaticamente:
              type: boolean
              description: Indica se o plantão foi gerado automaticamente
      400:
        description: Dados inválidos, formato de data inválido ou requisição sem dados
      404:
        description: Plantão não encontrado
      409:
        description: Conflito de disponibilidade, ausência ou escala
    """
    data = request.json
    if not data:
        return jsonify({"error": "Requisição sem dados"}), 400

    # Tenta obter plantão técnico
    plantao = Plantao.query.get(id)
    if plantao:
        # ========== VALIDAÇÕES GERAIS PARA TÉCNICO ==========
        # Se a data for alterada, precisamos revalidar tudo
        if "data" in data:
            try:
                nova_data = datetime.strptime(data["data"], "%Y-%m-%d").date()
            except (ValueError, TypeError):
                return (
                    jsonify(
                        {"error": "Formato de data inválido (YYYY-MM-DD)"}
                    ),
                    400,
                )

            # Se o plantão foi gerado automaticamente e a data muda, podemos mantê-lo como manual
            # Opcional: forçar regra de sábado/domingo
            if plantao.tipo == "P1" and nova_data.weekday() != 5:
                return (
                    jsonify({"error": "P1 deve ser alocado em um sábado"}),
                    400,
                )
            if plantao.tipo == "P2" and nova_data.weekday() != 6:
                # P2 também pode ocorrer em feriado, mas aqui simplificamos: apenas domingo
                # Se quiser permitir feriado, precisaria de uma lista de feriados
                return (
                    jsonify({"error": "P2 deve ser alocado em um domingo"}),
                    400,
                )

            # Se há técnicos alocados (atuais ou novos), precisamos revalidar disponibilidade
            tec_ids_atuais = plantao.get_tecnicos_ids()
            tec_ids_novos = data.get("tecnicos_ids", tec_ids_atuais)

            for tid in tec_ids_novos:
                tecnico = Tecnico.query.get(tid)
                if (
                    not tecnico
                    or not tecnico.ativo
                    or not tecnico.pode_plantao
                ):
                    return (
                        jsonify({"error": f"Técnico inválido (id {tid})"}),
                        400,
                    )
                if not _disponivel_periodo(
                    tecnico_id=tid,
                    inicio=nova_data,
                    fim=nova_data + timedelta(days=1),
                ):
                    return (
                        jsonify(
                            {
                                "error": f"Técnico {tecnico.nome} não está disponível na data {nova_data}"
                            }
                        ),
                        409,
                    )
                if _em_conflito(
                    tecnico_id=tid,
                    inicio=nova_data,
                    fim=nova_data + timedelta(days=1),
                    plantao_atual_id=plantao.id,
                    tipo=plantao.tipo,
                ):
                    return (
                        jsonify(
                            {
                                "error": f"Técnico {tecnico.nome} já está escalado em outro plantão nesta data"
                            }
                        ),
                        409,
                    )

            # Se passou, atualiza a data
            plantao.data = nova_data
            # Marcar como não automático porque foi alterado manualmente
            if "gerado_automaticamente" not in data:
                plantao.gerado_automaticamente = False

        # ========== ATUALIZAÇÃO DE EQUIPE ==========
        if "equipe_id" in data:
            equipe_id = data["equipe_id"]
            if equipe_id is not None:
                equipe = Equipe.query.get(equipe_id)
                if not equipe or not equipe.ativo:
                    return (
                        jsonify({"error": "Equipe inexistente ou inativa"}),
                        400,
                    )
            plantao.equipe_id = equipe_id
            if "gerado_automaticamente" not in data:
                plantao.gerado_automaticamente = False

        # ========== ATUALIZAÇÃO DE TÉCNICOS ==========
        if "tecnicos_ids" in data:
            tec_ids = data["tecnicos_ids"]
            if not isinstance(tec_ids, list):
                return (
                    jsonify({"error": "Formato inválido para tecnicos_ids"}),
                    400,
                )

            inicio_valid = plantao.data
            fim_valid = plantao.data + timedelta(days=1)

            for tid in tec_ids:
                tecnico = Tecnico.query.get(tid)
                if (
                    not tecnico
                    or not tecnico.ativo
                    or not tecnico.pode_plantao
                ):
                    return (
                        jsonify({"error": f"Técnico inválido (id {tid})"}),
                        400,
                    )
                if not _disponivel_periodo(
                    tecnico_id=tid, inicio=inicio_valid, fim=fim_valid
                ):
                    return (
                        jsonify(
                            {
                                "error": f"Técnico {tecnico.nome} não está disponível no período"
                            }
                        ),
                        409,
                    )
                if _em_conflito(
                    tecnico_id=tid,
                    inicio=inicio_valid,
                    fim=fim_valid,
                    plantao_atual_id=plantao.id,
                    tipo=plantao.tipo,
                ):
                    return (
                        jsonify(
                            {
                                "error": f"Técnico {tecnico.nome} já está escalado em outro plantão no período"
                            }
                        ),
                        409,
                    )

            plantao.set_tecnicos(tec_ids)
            if "gerado_automaticamente" not in data:
                plantao.gerado_automaticamente = False

            # Se não foi definida equipe, tenta obter do primeiro técnico
            if plantao.equipe_id is None and tec_ids:
                primeiro = Tecnico.query.get(tec_ids[0])
                if primeiro and primeiro.equipe_id:
                    plantao.equipe_id = primeiro.equipe_id

        # ========== STATUS ==========
        if "status" in data:
            plantao.status = data["status"]
            if "gerado_automaticamente" not in data:
                plantao.gerado_automaticamente = False

        if "gerado_automaticamente" in data:
            plantao.gerado_automaticamente = data["gerado_automaticamente"]

        db.session.commit()
        return jsonify(
            {
                "id": plantao.id,
                "tipo": plantao.tipo,
                "data": plantao.data.isoformat(),
                "equipe_id": plantao.equipe_id,
                "status": plantao.status,
                "tecnicos_ids": plantao.get_tecnicos_ids(),
                "gerado_automaticamente": plantao.gerado_automaticamente,
            }
        )

    # ========== PLANTÃO SUPERVISOR ==========
    sup = PlantaoSupervisor.query.get(id)
    if sup:
        # Se o período for alterado, precisamos revalidar o supervisor
        data_inicio_antiga = sup.data_inicio
        data_fim_antiga = sup.data_fim

        if "data_inicio" in data:
            try:
                nova_inicio = datetime.strptime(
                    data["data_inicio"], "%Y-%m-%d"
                ).date()
            except (ValueError, TypeError):
                return (
                    jsonify({"error": "Formato inválido para data_inicio"}),
                    400,
                )
            sup.data_inicio = nova_inicio
        if "data_fim" in data:
            try:
                nova_fim = datetime.strptime(
                    data["data_fim"], "%Y-%m-%d"
                ).date()
            except (ValueError, TypeError):
                return (
                    jsonify({"error": "Formato inválido para data_fim"}),
                    400,
                )
            sup.data_fim = nova_fim

        # Se algum dos limites mudou, revalidar supervisor atual (ou o novo que será setado)
        periodo_alterado = "data_inicio" in data or "data_fim" in data
        supervisor_id_atual = sup.supervisor_id
        supervisor_id_novo = data.get("supervisor_id", supervisor_id_atual)

        if periodo_alterado or "supervisor_id" in data:
            # Validar supervisor
            supervisor = Supervisor.query.get(supervisor_id_novo)
            if not supervisor or not supervisor.ativo:
                return (
                    jsonify({"error": "Supervisor inválido ou inativo"}),
                    400,
                )

            # Verificar ausência total no período
            if _ausencia_cobre_todo_periodo(
                supervisor.id, sup.data_inicio, sup.data_fim
            ):
                return (
                    jsonify(
                        {
                            "error": "Supervisor está ausente em todo o período do plantão"
                        }
                    ),
                    409,
                )

            # Verificar conflito com outros plantões supervisor (exceto ele mesmo)
            conflito = PlantaoSupervisor.query.filter(
                PlantaoSupervisor.id != sup.id,
                PlantaoSupervisor.supervisor_id == supervisor.id,
                PlantaoSupervisor.data_inicio <= sup.data_fim,
                PlantaoSupervisor.data_fim >= sup.data_inicio,
            ).first()
            if conflito:
                return (
                    jsonify(
                        {
                            "error": f"Supervisor já está escalado em outro plantão de {conflito.data_inicio} a {conflito.data_fim}"
                        }
                    ),
                    409,
                )

            sup.supervisor_id = supervisor.id

            # Se houve alteração de datas, marcar como não automático (opcional)
            if periodo_alterado and "gerado_automaticamente" not in data:
                sup.gerado_automaticamente = False

        if "gerado_automaticamente" in data:
            sup.gerado_automaticamente = data["gerado_automaticamente"]

        db.session.commit()
        return jsonify(
            {
                "id": sup.id,
                "tipo": "Supervisor",
                "data_inicio": sup.data_inicio.isoformat(),
                "data_fim": sup.data_fim.isoformat(),
                "supervisor_id": sup.supervisor_id,
                "gerado_automaticamente": sup.gerado_automaticamente,
            }
        )

    return jsonify({"error": "Plantão não encontrado"}), 404


@plantoes_bp.route("/plantoes/<string:id>", methods=["DELETE"])
def excluir_plantao(id):
    """
    Remove um plantão técnico ou de supervisor.
    ---
    summary: Remove plantão
    description: Remove um plantão técnico ou de supervisor pelo ID informado.
    tags:
      - Plantões
    parameters:
      - name: id
        in: path
        type: string
        required: true
        description: ID do plantão
    responses:
      200:
        description: Plantão removido com sucesso
        schema:
          type: object
          properties:
            message:
              type: string
              description: Mensagem de confirmação
      404:
        description: Plantão não encontrado
    """
    plantao = Plantao.query.get(id)
    if plantao:
        db.session.delete(plantao)
        db.session.commit()
        return jsonify({"message": "Plantão removido"})

    sup = PlantaoSupervisor.query.get(id)
    if sup:
        db.session.delete(sup)
        db.session.commit()
        return jsonify({"message": "Plantão de supervisor removido"})

    return jsonify({"error": "Plantão não encontrado"}), 404


# ─── Geração automática ─────────────────────


@plantoes_bp.route("/gerar-plantoes", methods=["POST"])
def gerar_plantoes():
    """
    Gera plantões automáticos para um mês.
    ---
    summary: Gera plantões automáticos
    description: Gera plantões automáticos para sábados, domingos, feriados nacionais do mês informado e plantões semanais de supervisor.
    tags:
      - Plantões
    consumes:
      - application/json
    produces:
      - application/json
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - ano
            - mes
          properties:
            ano:
              type: integer
              description: Ano de referência
            mes:
              type: integer
              description: Mês de referência
    responses:
      201:
        description: Plantões gerados com sucesso
        schema:
          type: object
          properties:
            message:
              type: string
              description: Mensagem com a quantidade de plantões gerados
            alertas:
              type: array
              description: Alertas gerados durante a escala
              items:
                type: string
      400:
        description: Dados inválidos ou ausência de equipes ativas
    """

    data = request.json
    if not data or "ano" not in data or "mes" not in data:
        return jsonify({"error": "Informe ano e mes"}), 400
    ano = int(data["ano"])
    mes = int(data["mes"])

    # Define limites exatos do mês (mais seguro que usar .like em colunas de data)
    _, ultimo_dia = calendar.monthrange(ano, mes)
    data_inicio_mes = date(ano, mes, 1)
    data_fim_mes = date(ano, mes, ultimo_dia)

    # 1. Apaga APENAS os plantões automáticos do mês corrente
    hoje = date.today()
    efetivo_inicio_mes = max(data_inicio_mes, hoje)

    if efetivo_inicio_mes <= data_fim_mes:
        Plantao.query.filter(
            Plantao.data >= efetivo_inicio_mes,
            Plantao.data <= data_fim_mes,
            Plantao.gerado_automaticamente == True,
        ).delete()

        # Plantão de supervisor: data_inicio no mês
        PlantaoSupervisor.query.filter(
            PlantaoSupervisor.data_inicio >= efetivo_inicio_mes,
            PlantaoSupervisor.data_inicio <= data_fim_mes,
            PlantaoSupervisor.gerado_automaticamente == True,
        ).delete()

        RodizioEq.query.filter(
            RodizioEq.data_plantao >= efetivo_inicio_mes,
            RodizioEq.data_plantao <= data_fim_mes,
        ).delete()

    db.session.commit()

    # 2. Obter feriados
    feriados = _obter_feriados(ano)

    # 3. Mapear equipes e técnicos ativos
    equipes_objs = Equipe.query.filter_by(ativo=True).all()
    if not equipes_objs:
        return jsonify({"error": "Nenhuma equipe ativa"}), 400

    # Dicionário equipe_id -> lista de técnicos (objetos)
    tecnicos_por_equipe = {}
    todos_tecnicos_ativos = []
    for eq in equipes_objs:
        tecs = [t for t in eq.tecnicos if t.ativo and t.pode_plantao]
        tecnicos_por_equipe[eq.id] = tecs
        todos_tecnicos_ativos.extend(tecs)

    alertas = []
    plantoes_criados = []
    ultimo_plantao_pendente = {}

    # 4. Coletar todas as datas que terão plantão
    datas_plantoes = set()

    # Sábados e domingos
    for dia in range(1, ultimo_dia + 1):
        try:
            d = date(ano, mes, dia)
            if d.weekday() in (5, 6):  # sábado ou domingo
                datas_plantoes.add(d)
        except ValueError:
            break

    # Feriados que não são sábado/domingo
    for f_str in feriados:
        f_date = datetime.strptime(f_str, "%Y-%m-%d").date()
        if (
            f_date.year == ano
            and f_date.month == mes
            and f_date.weekday() not in (5, 6)
        ):
            datas_plantoes.add(f_date)

    # Ordenar cronologicamente
    datas_ordenadas = sorted(datas_plantoes)

    # Dicionário para guardar a dupla do último P1 (para reserva no P2 da semana seguinte)
    # A chave será a data do sábado (P1)
    dupla_p1_por_sabado = {}

    # 5. Processar cada data em ordem
    for d in datas_ordenadas:
        if d < hoje:
            continue
        is_feriado = d.isoformat() in feriados
        # Determinar tipo
        if d.weekday() == 5:  # sábado
            tipo = "P2" if is_feriado else "P1"
        else:  # domingo ou feriado em outro dia
            tipo = "P2"

        existente = Plantao.query.filter_by(data=d, tipo=tipo).first()
        if not existente:
            inicio = d
            fim = d + timedelta(days=1)

            # Reserva: se for P2 e houver um sábado 7 dias antes com P1 não feriado
            tecnicos_reservados = None
            if tipo == "P2":
                sab_anterior = d - timedelta(days=8)
                if sab_anterior in dupla_p1_por_sabado:
                    tecnicos_reservados = dupla_p1_por_sabado[sab_anterior]
                else:
                    # Se o sábado anterior foi no mês passado, busca a lembrança direto no banco
                    plantao_anterior = Plantao.query.filter_by(
                        data=sab_anterior, tipo="P1"
                    ).first()
                    if plantao_anterior:
                        tecnicos_reservados = (
                            plantao_anterior.get_tecnicos_ids()
                        )

            # Candidatos elegíveis
            candidatos = []
            for t in todos_tecnicos_ativos:
                if not _disponivel_periodo(
                    tecnico_id=t.id, inicio=inicio, fim=fim
                ):
                    continue
                if _em_conflito(t.id, inicio, fim, tipo=tipo):
                    continue
                candidatos.append(t)

            # Selecionar 2 técnicos (se possível)
            escolhidos_ids, alertas_local, substituto_sugerido = (
                _selecionar_tecnicos_plantao(
                    d,
                    tipo,
                    candidatos,
                    tecnicos_por_equipe,
                    tecnicos_reservados=tecnicos_reservados,
                    ultimo_pendente=ultimo_plantao_pendente,
                )
            )
            # print(f"Escolhidos pela função: {escolhidos_ids}")
            # print(f"Alertas: {alertas_local}")
            alertas.extend(alertas_local)

            # Criar plantão
            if escolhidos_ids:
                plantao = Plantao(
                    data=d,
                    tipo=tipo,
                    equipe_id=None,  # pode ser nulo, pois alocamos técnicos específicos
                    gerado_automaticamente=True,
                )
                # print(
                #     f"Criando plantão {tipo} em {d} com técnicos {escolhidos_ids}"
                # )
                primeiro_tecnico = Tecnico.query.get(escolhidos_ids[0])
                if primeiro_tecnico and primeiro_tecnico.equipe_id:
                    plantao.equipe_id = primeiro_tecnico.equipe_id

                if tipo == "P2" and is_feriado and plantao.equipe_id:
                    equipe = Equipe.query.get(plantao.equipe_id)
                    if equipe and equipe.numero == 2:
                        eq_sugerida_id = _selecionar_eq_rodizio(d)
                        if eq_sugerida_id:
                            eq_sugerida = Equipe.query.get(eq_sugerida_id)
                            alertas.append(
                                f"A equipe noturna foi escalada para o plantão do feriado no dia "
                                f"{_format_date_br(d)}. Sugestão de rodízio: Equipe {eq_sugerida.numero}."
                            )
                            _registrar_rodizio(d, eq_sugerida_id)
                        else:
                            alertas.append(
                                f"A equipe noturna foi escalada para o plantão do feriado no dia "
                                f"{_format_date_br(d)}, mas não há equipe duplada disponível para rodízio. Escolha manualmente."
                            )

                plantao.set_tecnicos(escolhidos_ids)
                db.session.add(plantao)
                plantoes_criados.append(plantao)

                for tid in escolhidos_ids:
                    ultimo_plantao_pendente[tid] = d

                if tipo == "P1":
                    dupla_p1_por_sabado[d] = escolhidos_ids
                    # print(
                    #     f"Registrada reserva para P1 em {d}: {escolhidos_ids} -> dupla_p1_por_sabado[{d}] = {dupla_p1_por_sabado[d]}"
                    # )

            else:
                alertas.append(
                    f"Nenhum técnico disponível para {_format_date_br(sab)} {tipo}"
                )

        if d.weekday() == 5 and not is_feriado:
            _criar_pk_e_fc(
                d,
                todos_tecnicos_ativos,
                alertas,
                ultimo_plantao_pendente,
                data_inicio_mes,
                feriados=feriados
            )

    # 7. Plantões de supervisor para cada sábado do mês
    ultimo = PlantaoSupervisor.query.order_by(
        PlantaoSupervisor.data_inicio.desc()
    ).first()
    ultimo_id = ultimo.supervisor_id if ultimo else None

    supervisores_ativos = (
        Supervisor.query.filter_by(ativo=True).order_by(Supervisor.id).all()
    )
    ids_ativos = [s.id for s in supervisores_ativos]

    sabados = [d for d in datas_ordenadas if d.weekday() == 5]
    for sab in sabados:
        inicio = sab
        fim = sab + timedelta(days=6)

        existente = PlantaoSupervisor.query.filter(
            PlantaoSupervisor.data_inicio == inicio
        ).first()
        if existente:
            ultimo_id = existente.supervisor_id
            continue

        if not ids_ativos:
            alertas.append(
                f"Nenhum supervisor ativo para plantão de {_format_date_br(inicio)} a {_format_date_br(fim)}"
            )
            continue

        if ultimo_id in ids_ativos:
            idx = ids_ativos.index(ultimo_id)
            idx = (idx + 1) % len(ids_ativos)
        else:
            idx = 0

        supervisor_escalado = None
        alerta_parcial = None

        for tentativa in range(len(ids_ativos) * 2):
            cand_id = ids_ativos[(idx + tentativa) % len(ids_ativos)]
            # Se ausência cobre o período todo, pula
            if _ausencia_cobre_todo_periodo(cand_id, inicio, fim):
                continue
            # Se chegou aqui, pode escalar, mesmo com ausência parcial
            supervisor_escalado = Supervisor.query.get(cand_id)
            dias_ausencia = _dias_ausencia_no_periodo(cand_id, inicio, fim)
            if dias_ausencia:
                dias_str = ", ".join(_format_date_br(d) for d in dias_ausencia)
                alerta_parcial = f"Supervisor {supervisor_escalado.nome} escalado para plantão de {_format_date_br(inicio)} a {_format_date_br(fim)}, mas estará ausente nos dias: {dias_str}. Necessário substituição nesses dias."
            break

        if supervisor_escalado is None:
            alertas.append(
                f"Nenhum supervisor disponível para plantão de {_format_date_br(inicio)} a {_format_date_br(fim)}"
            )
            continue

        ps = PlantaoSupervisor(
            data_inicio=inicio,
            data_fim=fim,
            supervisor_id=supervisor_escalado.id,
            gerado_automaticamente=True,
        )
        db.session.add(ps)
        plantoes_criados.append(ps)
        if alerta_parcial:
            alertas.append(alerta_parcial)

        ultimo_id = supervisor_escalado.id

    db.session.commit()

    return (
        jsonify(
            {
                "message": f"{len(plantoes_criados)} plantões gerados",
                "alertas": alertas,
            }
        ),
        201,
    )


@plantoes_bp.route("/plantoes/<string:id>/trocar", methods=["POST"])
def trocar_plantao(id):
    """
    Troca um técnico por outro ou um supervisor por outro.
    ---
    summary: Troca profissional em plantão
    description: Para plantões, troca tecnico_origem_id por tecnico_destino_id. Para plantões de supervisor, troca supervisor_origem_id por supervisor_destino_id.
    tags:
      - Plantões
    consumes:
      - application/json
    produces:
      - application/json
    parameters:
      - name: id
        in: path
        type: string
        required: true
        description: ID do plantão
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            tecnico_origem_id:
              type: integer
              description: ID do técnico que será removido (obrigatório se plantão for P1/P2)
            tecnico_destino_id:
              type: integer
              description: ID do técnico que entrará no lugar (obrigatório se plantão for P1/P2)
            supervisor_origem_id:
              type: integer
              description: ID do supervisor que será removido (obrigatório se plantão for Supervisor)
            supervisor_destino_id:
              type: integer
              description: ID do supervisor que entrará no lugar (obrigatório se plantão for Supervisor)
    responses:
      200:
        description: Troca realizada com sucesso
        schema:
          type: object
          properties:
            message:
              type: string
              description: Mensagem de confirmação
            plantao_id:
              type: string
              description: ID do plantão alterado
            novos_tecnicos_ids:
              type: array
              description: IDs dos técnicos após a troca, quando o plantão for técnico
              items:
                type: integer
            novo_supervisor_id:
              type: integer
              description: ID do supervisor após a troca, quando o plantão for de supervisor
            status:
              type: string
              description: Status atualizado do plantão
      400:
        description: Dados inválidos
      404:
        description: Plantão não encontrado
      409:
        description: Conflito de disponibilidade
      500:
        description: Alocação original não encontrada
    """
    data = request.json
    if not data:
        return jsonify({"error": "Requisição sem dados"}), 400

    # Tenta obter plantão técnico
    plantao = Plantao.query.get(id)
    if plantao:
        if plantao.tipo not in ("P1", "P2", "PK", "FC"):
            return (
                jsonify({"error": "Tipo de plantão não suportado para troca"}),
                400,
            )

        if "tecnico_origem_id" not in data or "tecnico_destino_id" not in data:
            return (
                jsonify(
                    {
                        "error": "Campos obrigatórios: tecnico_origem_id, tecnico_destino_id"
                    }
                ),
                400,
            )

        origem_id = data["tecnico_origem_id"]
        destino_id = data["tecnico_destino_id"]

        if origem_id == destino_id:
            return (
                jsonify({"error": "Técnico origem e destino são o mesmo"}),
                400,
            )

        # Verifica se origem está alocado
        tecnicos_ids = plantao.get_tecnicos_ids()
        if origem_id not in tecnicos_ids:
            return (
                jsonify(
                    {"error": "Técnico origem não está alocado neste plantão"}
                ),
                400,
            )

        # Valida destino
        destino = Tecnico.query.get(destino_id)
        if not destino or not destino.ativo or not destino.pode_plantao:
            return (
                jsonify({"error": "Técnico destino inválido ou inativo"}),
                400,
            )

        # Verifica disponibilidade do destino no período do plantão
        inicio = plantao.data
        fim = plantao.data + timedelta(days=1)

        if not _disponivel_periodo(
            tecnico_id=destino_id, inicio=inicio, fim=fim
        ):
            return (
                jsonify(
                    {"error": "Técnico destino não está disponível no período"}
                ),
                409,
            )

        if _em_conflito(
            destino_id,
            inicio,
            fim,
            plantao_atual_id=plantao.id,
            tipo=plantao.tipo,
        ):
            return (
                jsonify(
                    {
                        "error": "Técnico destino já está escalado em outro plantão no período"
                    }
                ),
                409,
            )

        # Realiza a troca
        aloc = PlantaoTecnico.query.filter_by(
            plantao_id=plantao.id, tecnico_id=origem_id
        ).first()
        if not aloc:
            return jsonify({"error": "Alocação original não encontrada"}), 500

        aloc.tecnico_id = destino_id
        plantao.status = "trocado"
        plantao.gerado_automaticamente = False
        db.session.commit()

        return (
            jsonify(
                {
                    "message": f"Técnico {origem_id} substituído por {destino_id} no plantão {plantao.id}",
                    "plantao_id": plantao.id,
                    "novos_tecnicos_ids": plantao.get_tecnicos_ids(),
                    "status": plantao.status,
                }
            ),
            200,
        )

    # Tenta obter plantão supervisor
    ps = PlantaoSupervisor.query.get(id)
    if ps:
        return _trocar_supervisor(ps, data)

    return jsonify({"error": "Plantão não encontrado"}), 404
