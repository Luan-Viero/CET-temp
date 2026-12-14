from flask import Blueprint, jsonify, request
from models import Ausencia, db, Supervisor, Tecnico
from datetime import datetime
from uuid import UUID

ausencias_bp = Blueprint("ausencias", __name__)


# ─── Funções auxiliares de validação ────


def _sobrepoe_ausencia(
    tecnico_id, supervisor_id, inicio, fim, ignorar_id=None
):
    """Retorna True se já existe ausência sobreposta para o técnico ou supervisor."""
    query = Ausencia.query.filter(
        Ausencia.inicio <= fim,
        Ausencia.fim >= inicio,
    )
    if tecnico_id is not None:
        query = query.filter(Ausencia.tecnico_id == tecnico_id)
    else:
        query = query.filter(Ausencia.supervisor_id == supervisor_id)

    if ignorar_id:
        query = query.filter(Ausencia.id != ignorar_id)
    return db.session.query(query.exists()).scalar()


# ─── Rotas ─────────────────────────────


@ausencias_bp.route("/ausencias", methods=["GET"])
def listar_ausencias():
    """
    Lista todas as ausências cadastradas para técnicos e supervisores.
    ---
    tags:
      - Ausências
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
      - name: tecnico_id
        in: query
        type: integer
        description: Filtrar por ID do técnico
      - name: supervisor_id
        in: query
        type: integer
        description: Filtrar por ID do supervisor
      - name: tipo
        in: query
        type: string
        enum: [ferias, folga]
        description: Tipo da ausência
      - name: motivo
        in: query
        type: string
        description: Motivo da ausência
      - name: inicio
        in: query
        type: string
        format: date
        description: Data de início (YYYY-MM-DD) – retorna ausências que começam a partir dessa data
      - name: fim
        in: query
        type: string
        format: date
        description: Data de fim (YYYY-MM-DD) – retorna ausências que terminam até essa data
    responses:
      200:
        description: Lista de ausências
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
                    description: ID da ausência
                  tipo:
                    type: string
                    enum: [ferias, folga]
                    description: Tipo da ausência
                  tecnico_id:
                    type: integer
                    description: ID do técnico vinculado à ausência
                  supervisor_id:
                    type: integer
                    description: ID do supervisor vinculado à ausência
                  inicio:
                    type: string
                    format: date
                    description: Data de início da ausência
                  fim:
                    type: string
                    format: date
                    description: Data de fim da ausência
                  motivo:
                    type: string
                    description: Motivo da ausência
            total:
              type: integer
              description: Total de ausências encontradas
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
    # Parâmetros de paginação
    page = request.args.get("page", default=1, type=int)
    per_page = request.args.get("per_page", default=20, type=int)
    if page < 1:
        page = 1
    if per_page < 1:
        per_page = 20
    if per_page > 100:
        per_page = 100

    # Filtros
    tecnico_id = request.args.get("tecnico_id", type=int)
    supervisor_id = request.args.get("supervisor_id", type=int)
    tipo = request.args.get("tipo")
    motivo = request.args.get("motivo")
    inicio_str = request.args.get("inicio")
    fim_str = request.args.get("fim")

    query = Ausencia.query

    if tecnico_id is not None:
        query = query.filter(Ausencia.tecnico_id == tecnico_id)
    if supervisor_id is not None:
        query = query.filter(Ausencia.supervisor_id == supervisor_id)
    if tipo:
        if tipo not in ("ferias", "folga"):
            return jsonify({"error": "Tipo de ausência inválido"}), 400
        query = query.filter(Ausencia.tipo == tipo)
    if motivo:
        query = query.filter(Ausencia.motivo == motivo)
    if inicio_str:
        try:
            inicio = datetime.strptime(inicio_str, "%Y-%m-%d").date()
            query = query.filter(Ausencia.inicio >= inicio)
        except ValueError:
            return (
                jsonify(
                    {
                        "error": "Formato de data inválido para 'inicio'. Use YYYY-MM-DD"
                    }
                ),
                400,
            )
    if fim_str:
        try:
            fim = datetime.strptime(fim_str, "%Y-%m-%d").date()
            query = query.filter(Ausencia.fim <= fim)
        except ValueError:
            return (
                jsonify(
                    {
                        "error": "Formato de data inválido para 'fim'. Use YYYY-MM-DD"
                    }
                ),
                400,
            )

    query = query.order_by(Ausencia.inicio.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    ausencias = pagination.items

    return jsonify(
        {
            "itens": [
                {
                    "id": a.id,
                    "tipo": a.tipo,
                    "tecnico_id": a.tecnico_id,
                    "supervisor_id": a.supervisor_id,
                    "inicio": a.inicio.isoformat() if a.inicio else None,
                    "fim": a.fim.isoformat() if a.fim else None,
                    "motivo": a.motivo,
                }
                for a in ausencias
            ],
            "total": pagination.total,
            "page": pagination.page,
            "pages": pagination.pages,
            "per_page": pagination.per_page,
        }
    )


@ausencias_bp.route("/ausencias", methods=["POST"])
def criar_ausencia():
    """
    Cria uma nova ausência para um técnico ou supervisor.
    ---
    tags:
      - Ausências
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - tipo
            - inicio
            - fim
          description: Informe exatamente um dos campos tecnico_id ou supervisor_id.
          properties:
            tipo:
              type: string
              enum: [ferias, folga]
              description: Tipo da ausência
            tecnico_id:
              type: integer
              description: ID do técnico vinculado à ausência
            supervisor_id:
              type: integer
              description: ID do supervisor vinculado à ausência
            inicio:
              type: string
              format: date
              description: Data de início da ausência
            fim:
              type: string
              format: date
              description: Data de fim da ausência
            motivo:
              type: string
              enum:
                - atestado_obito
                - atestado_medico
                - atestado_acompanhamento_medico
                - licenca_casamento
                - trabalho_eleitoral
                - comparecimento_militar
                - treinamento
                - licenca_maternidade_paternidade
                - comparecimento_justica
                - folga_sindicato
              description: Motivo da ausência
    responses:
      201:
        description: Ausência criada com sucesso
        schema:
          type: object
          properties:
            id:
              type: string
              description: ID da ausência criada
            tipo:
              type: string
              enum: [ferias, folga]
              description: Tipo da ausência
            tecnico_id:
              type: integer
              description: ID do técnico vinculado à ausência
            supervisor_id:
              type: integer
              description: ID do supervisor vinculado à ausência
            inicio:
              type: string
              format: date
              description: Data de início da ausência
            fim:
              type: string
              format: date
              description: Data de fim da ausência
            motivo:
              type: string
              description: Motivo da ausência
      400:
        description: Dados inválidos ou campos obrigatórios ausentes
      404:
        description: Técnico ou supervisor não encontrado
      409:
        description: Conflito com ausências existentes
    """
    data = request.json
    if not data:
        return jsonify({"error": "Requisição sem dados"}), 400

    for campo in ("tipo", "inicio", "fim"):
        if campo not in data:
            return (
                jsonify({"error": f"Campo obrigatório ausente: {campo}"}),
                400,
            )

    tem_tecnico = "tecnico_id" in data and data["tecnico_id"] is not None
    tem_supervisor = (
        "supervisor_id" in data and data["supervisor_id"] is not None
    )
    if tem_tecnico == tem_supervisor:
        return (
            jsonify(
                {
                    "error": "Informe exatamente um dos campos: tecnico_id ou supervisor_id"
                }
            ),
            400,
        )

    tipo = data["tipo"]
    if tipo not in ("ferias", "folga"):
        return jsonify({"error": "Tipo de ausência inválido"}), 400

    tecnico_id = data.get("tecnico_id")
    supervisor_id = data.get("supervisor_id")

    if tecnico_id is not None:
        if not Tecnico.query.get(tecnico_id):
            return jsonify({"error": "Técnico não encontrado"}), 404

    if supervisor_id is not None:
        if not Supervisor.query.get(supervisor_id):
            return jsonify({"error": "Supervisor não encontrado"}), 404

    try:
        inicio = datetime.strptime(data["inicio"], "%Y-%m-%d").date()
        fim = datetime.strptime(data["fim"], "%Y-%m-%d").date()
    except ValueError:
        return (
            jsonify({"error": "Formato de data inválido. Use YYYY-MM-DD"}),
            400,
        )

    if fim < inicio:
        return (
            jsonify(
                {"error": "A data fim não pode ser anterior à data início"}
            ),
            400,
        )

    motivo = data.get("motivo")
    if not motivo or motivo == "":
        motivo = None
    if motivo:
        if motivo not in (
            "atestado_obito",
            "atestado_medico",
            "atestado_acompanhamento_medico",
            "licenca_casamento",
            "trabalho_eleitoral",
            "comparecimento_militar",
            "treinamento",
            "licenca_maternidade_paternidade",
            "comparecimento_justica",
            "folga_sindicato",
            "desconto_em_horas",
        ):
            return jsonify({"error": "Motivo inválido"}), 400

    # Verifica sobreposição com qualquer outra ausência da pessoa informada
    if _sobrepoe_ausencia(tecnico_id, supervisor_id, inicio, fim):
        return (
            jsonify(
                {"error": "Já existe uma ausência que sobrepõe esse período"}
            ),
            409,
        )

    ausencia = Ausencia(
        tecnico_id=tecnico_id,
        supervisor_id=supervisor_id,
        tipo=tipo,
        motivo=motivo,
        inicio=inicio,
        fim=fim,
    )
    db.session.add(ausencia)
    db.session.commit()

    return (
        jsonify(
            {
                "id": ausencia.id,
                "tipo": ausencia.tipo,
                "tecnico_id": ausencia.tecnico_id,
                "supervisor_id": ausencia.supervisor_id,
                "inicio": ausencia.inicio.isoformat(),
                "fim": ausencia.fim.isoformat(),
                "motivo": ausencia.motivo,
            }
        ),
        201,
    )


@ausencias_bp.route("/ausencias/<string:id>", methods=["DELETE"])
def excluir_ausencia(id):
    """
    Exclui uma ausência pelo ID.
    ---
    tags:
      - Ausências
    parameters:
      - name: id
        in: path
        type: string
        required: true
        description: ID da ausência a ser excluída
    responses:
      200:
        description: Ausência removida com sucesso
        schema:
          type: object
          properties:
            message:
              type: string
              description: Mensagem de confirmação
      400:
        description: ID inválido
      404:
        description: Ausência não encontrada
    """
    try:
        UUID(id)
    except ValueError:
        return jsonify({"error": "ID inválido"}), 400

    ausencia = Ausencia.query.get(id)
    if not ausencia:
        return jsonify({"error": "Ausência não encontrada"}), 404

    db.session.delete(ausencia)
    db.session.commit()
    return jsonify({"message": "Ausência removida com sucesso"}), 200
