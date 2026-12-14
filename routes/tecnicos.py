from flask import Blueprint, jsonify, request
from models import Ausencia, db, Equipe, Tecnico
from datetime import date
from sqlalchemy import exists
from routes.utils import _data_referencia

tecnicos_bp = Blueprint("tecnicos", __name__)


def _tecnico_disponivel(tecnico_id, data=None):
    """Retorna True se o técnico está ativo e sem ausência na data de referência."""
    tecnico = Tecnico.query.get(tecnico_id)
    if not tecnico or not tecnico.ativo:
        return False
    if data is None:
        data = date.today()
    tem_ausencia = db.session.query(
        exists().where(
            Ausencia.tecnico_id == tecnico_id,
            Ausencia.inicio <= data,
            Ausencia.fim >= data,
        )
    ).scalar()

    return not tem_ausencia


@tecnicos_bp.route("/tecnicos", methods=["GET"])
def listar_tecnicos():
    """
    Lista todos os técnicos cadastrados.
    ---
    tags:
      - Técnicos
    responses:
      200:
        description: Lista de técnicos
        schema:
          type: array
          items:
            type: object
            properties:
              id:
                type: integer
                description: ID do técnico
              nome:
                type: string
                description: Nome do técnico
              equipe_id:
                type: integer
                description: ID da equipe associada ao técnico
              ativo:
                type: boolean
                description: Indica se o técnico está ativo
              pode_plantao:
                type: boolean
                description: Indica se o técnico pode ser escalado em plantão
              horario_inicio:
                type: string
                description: Horário de início da disponibilidade
              horario_fim:
                type: string
                description: Horário de fim da disponibilidade
              disponivel:
                type: boolean
                description: Indica se o técnico está disponível (ativo e sem ausência na data de referência)
              observacao:
                type: string
                description: Observação associada ao técnico
    """
    data_ref = _data_referencia()

    tecnicos = Tecnico.query.filter_by(ativo=True).all()
    return jsonify(
        [
            {
                "id": t.id,
                "nome": t.nome,
                "equipe_id": t.equipe_id,
                "ativo": t.ativo,
                "pode_plantao": t.pode_plantao,
                "horario_inicio": t.horario_inicio,
                "horario_fim": t.horario_fim,
                "disponivel": _tecnico_disponivel(t.id, data_ref),
                "observacao": t.observacao,
            }
            for t in tecnicos
        ]
    )


@tecnicos_bp.route("/tecnicos", methods=["POST"])
def criar_tecnico():
    """
    Cria um novo técnico.
    ---
    tags:
      - Técnicos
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
              description: Nome do técnico
            equipe_id:
              type: integer
              description: ID da equipe associada ao técnico
            pode_plantao:
              type: boolean
              description: Indica se o técnico pode ser escalado em plantão
            horario_inicio:
              type: string
              description: Horário de início da disponibilidade
            horario_fim:
              type: string
              description: Horário de fim da disponibilidade
    responses:
      201:
        description: Técnico criado com sucesso
        schema:
          type: object
          properties:
            id:
              type: integer
              description: ID do técnico criado
            nome:
              type: string
              description: Nome do técnico
            equipe_id:
              type: integer
              description: ID da equipe associada ao técnico
            ativo:
              type: boolean
              description: Indica se o técnico está ativo
            pode_plantao:
              type: boolean
              description: Indica se o técnico pode ser escalado em plantão
            horario_inicio:
              type: string
              description: Horário de início da disponibilidade
            horario_fim:
              type: string
              description: Horário de fim da disponibilidade
            disponivel:
              type: boolean
              description: Indica se o técnico está disponível (ativo e sem ausência hoje)
            observacao:
              type: string
              description: Observação associada ao técnico
      400:
        description: Campo obrigatório ausente
    """

    data_ref = _data_referencia()

    data = request.json
    if not data or "nome" not in data:
        return jsonify({"error": 'Campo "nome" é obrigatório'}), 400

    equipe_id = data.get("equipe_id")
    if equipe_id in (0, "", None):
        equipe_id = None
    else:
        equipe = Equipe.query.get(equipe_id)
        if not equipe:
            return jsonify({"error": "Equipe associada não encontrada"}), 400

    # Valores padrão
    tecnico = Tecnico(
        nome=data["nome"],
        equipe_id=equipe_id,
        ativo=True,
        pode_plantao=data.get("pode_plantao", True),
        horario_inicio=data.get("horario_inicio", "08:00"),
        horario_fim=data.get("horario_fim", "18:00"),
    )
    db.session.add(tecnico)
    db.session.commit()

    return (
        jsonify(
            {
                "id": tecnico.id,
                "nome": tecnico.nome,
                "equipe_id": tecnico.equipe_id,
                "ativo": tecnico.ativo,
                "pode_plantao": tecnico.pode_plantao,
                "horario_inicio": tecnico.horario_inicio,
                "horario_fim": tecnico.horario_fim,
                "disponivel": _tecnico_disponivel(tecnico.id, data_ref),
                "observacao": tecnico.observacao,
            }
        ),
        201,
    )


@tecnicos_bp.route("/tecnicos/<int:id>", methods=["GET"])
def obter_tecnico(id):
    """
    Obtém um técnico pelo ID.
    ---
    tags:
      - Técnicos
    parameters:
      - name: id
        in: path
        type: integer
        required: true
        description: ID do técnico
    responses:
      200:
        description: Dados do técnico
        schema:
          type: object
          properties:
            id:
              type: integer
              description: ID do técnico
            nome:
              type: string
              description: Nome do técnico
            equipe_id:
              type: integer
              description: ID da equipe associada ao técnico
            ativo:
              type: boolean
              description: Indica se o técnico está ativo
            pode_plantao:
              type: boolean
              description: Indica se o técnico pode ser escalado em plantão
            horario_inicio:
              type: string
              description: Horário de início da disponibilidade
            horario_fim:
              type: string
              description: Horário de fim da disponibilidade
            disponivel:
              type: boolean
              description: Indica se o técnico está disponível (ativo e sem ausência hoje)
            observacao:
              type: string
              description: Observação associada ao técnico
      404:
        description: Técnico não encontrado
    """

    data_ref = _data_referencia()
    t = Tecnico.query.get_or_404(id)
    return jsonify(
        {
            "id": t.id,
            "nome": t.nome,
            "equipe_id": t.equipe_id,
            "ativo": t.ativo,
            "pode_plantao": t.pode_plantao,
            "horario_inicio": t.horario_inicio,
            "horario_fim": t.horario_fim,
            "disponivel": _tecnico_disponivel(t.id, data_ref),
            "observacao": t.observacao,
        }
    )


@tecnicos_bp.route("/tecnicos/<int:id>", methods=["PUT"])
def atualizar_tecnico(id):
    """
    Atualiza os dados de um técnico.
    ---
    tags:
      - Técnicos
    parameters:
      - name: id
        in: path
        type: integer
        required: true
        description: ID do técnico
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            nome:
              type: string
              description: Novo nome do técnico
            equipe_id:
              type: integer
              description: Novo ID da equipe associada ao técnico
            ativo:
              type: boolean
              description: Indica se o técnico está ativo
            pode_plantao:
              type: boolean
              description: Indica se o técnico pode ser escalado em plantão
            horario_inicio:
              type: string
              description: Horário de início da disponibilidade
            horario_fim:
              type: string
              description: Horário de fim da disponibilidade
    responses:
      200:
        description: Técnico atualizado com sucesso
        schema:
          type: object
          properties:
            id:
              type: integer
              description: ID do técnico
            nome:
              type: string
              description: Nome do técnico
            equipe_id:
              type: integer
              description: ID da equipe associada ao técnico
            ativo:
              type: boolean
              description: Indica se o técnico está ativo
            pode_plantao:
              type: boolean
              description: Indica se o técnico pode ser escalado em plantão
            horario_inicio:
              type: string
              description: Horário de início da disponibilidade
            horario_fim:
              type: string
              description: Horário de fim da disponibilidade
            disponivel:
              type: boolean
              description: Indica se o técnico está disponível (ativo e sem ausência hoje)
            observacao:
              type: string
              description: Observação associada ao técnico
      400:
        description: Requisição sem dados
      404:
        description: Técnico não encontrado
    """

    data_ref = _data_referencia()

    t = Tecnico.query.get_or_404(id)
    data = request.json
    if not data:
        return jsonify({"error": "Requisição sem dados"}), 400

    if "nome" in data:
        t.nome = data["nome"]
    if "equipe_id" in data:
        t.equipe_id = data["equipe_id"]
    if "ativo" in data:
        t.ativo = data["ativo"]
    if "pode_plantao" in data:
        t.pode_plantao = data["pode_plantao"]
    if "horario_inicio" in data:
        t.horario_inicio = data["horario_inicio"]
    if "horario_fim" in data:
        t.horario_fim = data["horario_fim"]

    db.session.commit()

    return jsonify(
        {
            "id": t.id,
            "nome": t.nome,
            "equipe_id": t.equipe_id,
            "ativo": t.ativo,
            "pode_plantao": t.pode_plantao,
            "horario_inicio": t.horario_inicio,
            "horario_fim": t.horario_fim,
            "disponivel": _tecnico_disponivel(t.id, data_ref),
            "observacao": t.observacao,
        }
    )


@tecnicos_bp.route("/tecnicos/<int:id>", methods=["DELETE"])
def desativar_tecnico(id):
    """
    Desativa um técnico pelo ID.
    ---
    tags:
      - Técnicos
    parameters:
      - name: id
        in: path
        type: integer
        required: true
        description: ID do técnico
    responses:
      200:
        description: Técnico desativado com sucesso
        schema:
          type: object
          properties:
            message:
              type: string
              description: Mensagem de confirmação
      404:
        description: Técnico não encontrado
    """
    t = Tecnico.query.get_or_404(id)
    t.ativo = False
    db.session.commit()
    return jsonify({"message": f"Técnico {t.nome} desativado com sucesso"})
