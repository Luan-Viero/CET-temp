from flask import Blueprint, jsonify, request
from models import db, Equipe, Tecnico

equipes_bp = Blueprint("equipes", __name__)


def _validar_tecnicos(ids):
    """Retorna (valido, erro, lista_de_objetos)."""
    tecnicos = []
    for tid in ids:
        t = Tecnico.query.get(tid)
        if t is None:
            return False, f"Técnico com id {tid} não encontrado", None
        if not t.ativo or not t.pode_plantao:
            return (
                False,
                f"Técnico {t.nome} (id {tid}) não está ativo/disponível",
                None,
            )
        tecnicos.append(t)
    return True, None, tecnicos


@equipes_bp.route("/equipes", methods=["GET"])
def listar_equipes():
    """
    Lista todas as equipes cadastradas.
    ---
    tags:
      - Equipes
    responses:
      200:
        description: Lista de equipes
        schema:
          type: array
          items:
            type: object
            properties:
              id:
                type: integer
                description: ID da equipe
              numero:
                type: integer
                description: Número da equipe
              ativo:
                type: boolean
                description: Indica se a equipe esta ativa
              tecnicos_ids:
                type: array
                description: IDs dos técnicos associados à equipe
                items:
                  type: integer
    """
    equipes = Equipe.query.filter_by(ativo=True).all()
    return jsonify(
        [
            {
                "id": e.id,
                "numero": e.numero,
                "ativo": e.ativo,
                "tecnicos_ids": [t.id for t in e.tecnicos],
            }
            for e in equipes
        ]
    )


@equipes_bp.route("/equipes", methods=["POST"])
def criar_equipe():
    """
    Cria uma nova equipe.
    ---
    tags:
      - Equipes
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          required:
            - numero
          properties:
            numero:
              type: integer
              description: Numero único da equipe
    responses:
      201:
        description: Equipe criada com sucesso
        schema:
          type: object
          properties:
            id:
              type: integer
              description: ID da equipe criada
            numero:
              type: integer
              description: Numero único da equipe
            ativo:
              type: boolean
              description: Indica se a equipe esta ativa
            tecnicos_ids:
              type: array
              description: IDs dos técnicos associados a equipe
              items:
                type: integer
      400:
        description: Campo obrigatório ausente
      409:
        description: Já existe equipe com o número informado
    """
    data = request.json
    if not data or "numero" not in data:
        return jsonify({"error": 'Campo "número" é obrigatório'}), 400
    
    numero = data["numero"]
    existente = Equipe.query.filter_by(numero=numero).first()

    if existente:
        if existente.ativo:
            return (
                jsonify(
                    {"error": f"Equipe com número {numero} já existe"}
                ),
                409,
            )
        else:
            existente.ativo = True
            db.session.commit()
            return jsonify(
                {
                    "id": existente.id,
                    "numero": existente.numero,
                    "ativo": True,
                    "tecnicos_ids": [t.id for t in existente.tecnicos],
                }
            ), 201

    e = Equipe(numero=numero, ativo=True)
    db.session.add(e)
    db.session.commit()

    return (
        jsonify(
            {
                "id": e.id,
                "numero": e.numero,
                "ativo": e.ativo,
                "tecnicos_ids": [],
            }
        ),
        201,
    )


@equipes_bp.route("/equipes/<int:id>", methods=["GET"])
def obter_equipe(id):
    """
    Obtém uma equipe pelo ID.
    ---
    tags:
      - Equipes
    parameters:
      - name: id
        in: path
        type: integer
        required: true
        description: ID da equipe
    responses:
      200:
        description: Dados da equipe
        schema:
          type: object
          properties:
            id:
              type: integer
              description: ID da equipe
            numero:
              type: integer
              description: Número da equipe
            ativo:
              type: boolean
              description: Indica se a equipe esta ativa
            tecnicos_ids:
              type: array
              description: IDs dos técnicos associados à equipe
              items:
                type: integer
      404:
        description: Equipe não encontrada
    """
    e = Equipe.query.get_or_404(id)
    return jsonify(
        {
            "id": e.id,
            "numero": e.numero,
            "ativo": e.ativo,
            "tecnicos_ids": [t.id for t in e.tecnicos],
        }
    )


@equipes_bp.route("/equipes/<int:id>", methods=["PUT"])
def atualizar_equipe(id):
    """
    Atualiza os dados de uma equipe.
    ---
    tags:
      - Equipes
    parameters:
      - name: id
        in: path
        type: integer
        required: true
        description: ID da equipe
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            numero:
              type: integer
              description: Novo número da equipe
            ativo:
              type: boolean
              description: Indica se a equipe esta ativa
            tecnicos_ids:
              type: array
              description: IDs dos técnicos que devem ficar associados à equipe
              items:
                type: integer
    responses:
      200:
        description: Equipe atualizada com sucesso
        schema:
          type: object
          properties:
            id:
              type: integer
              description: ID da equipe
            numero:
              type: integer
              description: Número da equipe
            ativo:
              type: boolean
              description: Indica se a equipe esta ativa
            tecnicos_ids:
              type: array
              description: IDs dos técnicos associados à equipe
              items:
                type: integer
      400:
        description: Dados inválidos, requisição vazia ou técnico indisponível
      404:
        description: Equipe não encontrada
      409:
        description: Já existe equipe com o número informado
    """
    e = Equipe.query.get_or_404(id)
    data = request.json
    if not data:
        return jsonify({"error": "Requisição sem dados"}), 400

    if "numero" in data and data["numero"] != e.numero:
        if Equipe.query.filter_by(numero=data["numero"]).first():
            return (
                jsonify(
                    {"error": f"Equipe com número {data['numero']} já existe"}
                ),
                409,
            )
        e.numero = data["numero"]

    if "ativo" in data:
        e.ativo = data["ativo"]

    if "tecnicos_ids" in data:
        valido, erro, tecnicos_validos = _validar_tecnicos(
            data["tecnicos_ids"]
        )
        if not valido:
            return jsonify({"error": erro}), 400

        # Remove todos os atuais
        Tecnico.query.filter_by(equipe_id=e.id).update({"equipe_id": None})
        # Associa os novos
        for t in tecnicos_validos:
            t.equipe_id = e.id

    db.session.commit()

    # Recarrega a lista de técnicos para retornar atualizada
    return jsonify(
        {
            "id": e.id,
            "numero": e.numero,
            "ativo": e.ativo,
            "tecnicos_ids": [t.id for t in e.tecnicos],
        }
    )


@equipes_bp.route("/equipes/<int:id>", methods=["DELETE"])
def desativar_equipe(id):
    """
    Desativa uma equipe pelo ID.
    ---
    tags:
      - Equipes
    parameters:
      - name: id
        in: path
        type: integer
        required: true
        description: ID da equipe
    responses:
      200:
        description: Equipe desativada com sucesso
        schema:
          type: object
          properties:
            message:
              type: string
              description: Mensagem de confirmação
      400:
        description: Equipe já está desativada
      404:
        description: Equipe não encontrada
      409:
        description: Equipe possui técnicos vinculados; remova-os antes
    """
    e = Equipe.query.get_or_404(id)

    if not e.ativo:
        return jsonify({"error": f"Equipe {e.numero} já está desativada"}), 400

    if e.tecnicos.count() > 0:
        return (
            jsonify(
                {
                    "error": f"Equipe {e.numero} possui técnicos vinculados; remova-os antes de desativar"
                }
            ),
            409,
        )
    e.ativo = False
    db.session.commit()
    return jsonify({"message": f"Equipe {e.numero} desativada com sucesso"})
