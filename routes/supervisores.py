from flask import Blueprint, jsonify, request
from models import Ausencia, db, Supervisor
from datetime import date
from sqlalchemy import exists
from routes.utils import _data_referencia

supervisores_bp = Blueprint("supervisores", __name__)


def _supervisor_disponivel(supervisor_id, data_referencia=None):
    """Retorna True se o supervisor está ativo e sem ausência na data referencia."""
    supervisor = Supervisor.query.get(supervisor_id)
    if not supervisor or not supervisor.ativo:
        return False
    if data_referencia is None:
        data_referencia = date.today()
    tem_ausencia = db.session.query(
        exists().where(
            Ausencia.supervisor_id == supervisor_id,
            Ausencia.inicio <= data_referencia,
            Ausencia.fim >= data_referencia,
        )
    ).scalar()

    return not tem_ausencia


@supervisores_bp.route("/supervisores", methods=["GET"])
def listar_supervisores():
    """
    Lista todos os supervisores cadastrados.
    ---
    tags:
      - Supervisores
    responses:
      200:
        description: Lista de supervisores
        schema:
          type: array
          items:
            type: object
            properties:
              id:
                type: integer
                description: ID do supervisor
              nome:
                type: string
                description: Nome do supervisor
              ativo:
                type: boolean
                description: Indica se o supervisor está ativo
              disponivel:
                type: boolean
                description: Indica se o supervisor está disponível (ativo e sem ausência hoje)
              observacao:
                type: string
                description: Observação associada ao supervisor
    """
    data_ref = _data_referencia()
    sups = Supervisor.query.filter_by(ativo=True).all()
    return jsonify(
        [
            {
                "id": s.id,
                "nome": s.nome,
                "ativo": s.ativo,
                "disponivel": _supervisor_disponivel(s.id, data_ref),
                "observacao": s.observacao,
            }
            for s in sups
        ]
    )


@supervisores_bp.route("/supervisores", methods=["POST"])
def criar_supervisor():
    """
    Cria um novo supervisor.
    ---
    tags:
      - Supervisores
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - nome
          properties:
            nome:
              type: string
              description: Nome do supervisor
            observacao:
              type: string
              description: Observação associada ao supervisor
    responses:
      201:
        description: Supervisor criado com sucesso
        schema:
          type: object
          properties:
            id:
              type: integer
              description: ID do supervisor criado
            nome:
              type: string
              description: Nome do supervisor
            ativo:
              type: boolean
              description: Indica se o supervisor está ativo
            disponivel:
              type: boolean
              description: Indica se o supervisor está disponível (ativo e sem ausência hoje)
            observacao:
              type: string
              description: Observação associada ao supervisor
      400:
        description: Campo obrigatório ausente
    """
    data_ref = _data_referencia()
    data = request.json
    if not data or "nome" not in data:
        return jsonify({"error": 'Campo "nome" é obrigatório'}), 400

    s = Supervisor(
        nome=data["nome"], ativo=True, observacao=data.get("observacao", "")
    )
    db.session.add(s)
    db.session.commit()

    return (
        jsonify(
            {
                "id": s.id,
                "nome": s.nome,
                "ativo": s.ativo,
                "disponivel": _supervisor_disponivel(s.id, data_ref),
                "observacao": s.observacao,
            }
        ),
        201,
    )


@supervisores_bp.route("/supervisores/<int:id>", methods=["GET"])
def obter_supervisor(id):
    """
    Obtém um supervisor pelo ID.
    ---
    tags:
      - Supervisores
    parameters:
      - name: id
        in: path
        type: integer
        required: true
        description: ID do supervisor
    responses:
      200:
        description: Dados do supervisor
        schema:
          type: object
          properties:
            id:
              type: integer
              description: ID do supervisor
            nome:
              type: string
              description: Nome do supervisor
            ativo:
              type: boolean
              description: Indica se o supervisor está ativo
            disponivel:
              type: boolean
              description: Indica se o supervisor está disponível (ativo e sem ausência hoje)
            observacao:
              type: string
              description: Observação associada ao supervisor
      404:
        description: Supervisor não encontrado
    """
    data_ref = _data_referencia()
    s = Supervisor.query.get_or_404(id)
    return jsonify(
        {
            "id": s.id,
            "nome": s.nome,
            "ativo": s.ativo,
            "disponivel": _supervisor_disponivel(s.id, data_ref),
            "observacao": s.observacao,
        }
    )


@supervisores_bp.route("/supervisores/<int:id>", methods=["PUT"])
def atualizar_supervisor(id):
    """
    Atualiza os dados de um supervisor.
    ---
    tags:
      - Supervisores
    parameters:
      - name: id
        in: path
        type: integer
        required: true
        description: ID do supervisor
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            nome:
              type: string
              description: Novo nome do supervisor
            ativo:
              type: boolean
              description: Indica se o supervisor está ativo
            observacao:
              type: string
              description: Observação associada ao supervisor
    responses:
      200:
        description: Supervisor atualizado com sucesso
        schema:
          type: object
          properties:
            id:
              type: integer
              description: ID do supervisor
            nome:
              type: string
              description: Nome do supervisor
            ativo:
              type: boolean
              description: Indica se o supervisor está ativo
            disponivel:
              type: boolean
              description: Indica se o supervisor está disponível (ativo e sem ausência hoje)
            observacao:
              type: string
              description: Observação associada ao supervisor
      400:
        description: Requisição sem dados
      404:
        description: Supervisor não encontrado
    """
    data_ref = _data_referencia()
    s = Supervisor.query.get_or_404(id)
    data = request.json
    if not data:
        return jsonify({"error": "Requisição sem dados"}), 400

    if "nome" in data:
        s.nome = data["nome"]
    if "ativo" in data:
        s.ativo = data["ativo"]
    if "observacao" in data:
        s.observacao = data["observacao"]

    db.session.commit()
    return jsonify(
        {
            "id": s.id,
            "nome": s.nome,
            "ativo": s.ativo,
            "disponivel": _supervisor_disponivel(s.id, data_ref),
            "observacao": s.observacao,
        }
    )


@supervisores_bp.route("/supervisores/<int:id>", methods=["DELETE"])
def desativar_supervisor(id):
    """
    Desativa um supervisor pelo ID.
    ---
    tags:
      - Supervisores
    parameters:
      - name: id
        in: path
        type: integer
        required: true
        description: ID do supervisor
    responses:
      200:
        description: Supervisor desativado com sucesso
        schema:
          type: object
          properties:
            message:
              type: string
              description: Mensagem de confirmação
      404:
        description: Supervisor não encontrado
    """
    s = Supervisor.query.get_or_404(id)
    s.ativo = False
    db.session.commit()
    return jsonify({"message": f"Supervisor {s.nome} desativado com sucesso"})
