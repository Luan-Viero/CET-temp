from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid

db = SQLAlchemy()


class Supervisor(db.Model):
    __tablename__ = "supervisores"
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    ativo = db.Column(db.Boolean, default=True)
    observacao = db.Column(db.Text, nullable=True)

    plantoes_supervisor = db.relationship(
        "PlantaoSupervisor", backref="supervisor", lazy="dynamic"
    )
    ausencias = db.relationship(
        "Ausencia", backref="supervisor", lazy="dynamic"
    )


class Equipe(db.Model):
    __tablename__ = "equipes"
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.Integer, nullable=False, unique=True)
    ativo = db.Column(db.Boolean, default=True)

    tecnicos = db.relationship("Tecnico", backref="equipe", lazy="dynamic")
    plantoes = db.relationship("Plantao", backref="equipe", lazy="dynamic")


class Tecnico(db.Model):
    __tablename__ = "tecnicos"
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    equipe_id = db.Column(
        db.Integer, db.ForeignKey("equipes.id"), nullable=True
    )
    ativo = db.Column(db.Boolean, default=True)
    pode_plantao = db.Column(db.Boolean, default=True)
    horario_inicio = db.Column(db.String(5), default="08:00")
    horario_fim = db.Column(db.String(5), default="18:00")
    observacao = db.Column(db.Text, nullable=True)

    ausencias = db.relationship("Ausencia", backref="tecnico", lazy="dynamic")
    plantao_alocacoes = db.relationship(
        "PlantaoTecnico", backref="tecnico", lazy="dynamic"
    )


class Plantao(db.Model):
    __tablename__ = "plantoes"
    id = db.Column(
        db.String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    data = db.Column(db.Date, nullable=False)
    tipo = db.Column(db.String(2))
    equipe_id = db.Column(db.Integer, db.ForeignKey("equipes.id"))
    gerado_automaticamente = db.Column(db.Boolean, default=False)
    status = db.Column(
        db.Enum("agendado", "realizado", "trocado", name="status_plantao"),
        default="agendado",
        nullable=False,
    )
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)

    # Agora os técnicos vêm pela tabela associativa
    tecnicos = db.relationship(
        "PlantaoTecnico", backref="plantao", cascade="all, delete-orphan"
    )

    # Método auxiliar para preencher técnicos a partir de dicionário {turno: [ids]}
    def set_tecnicos(self, tecnicos_ids):
        """Substitui a lista de técnicos alocados."""
        self.tecnicos = []
        for tid in tecnicos_ids:
            self.tecnicos.append(PlantaoTecnico(tecnico_id=tid))

    def get_tecnicos_ids(self):
        return [pt.tecnico_id for pt in self.tecnicos]


class PlantaoTecnico(db.Model):
    __tablename__ = "plantao_tecnico"
    id = db.Column(db.Integer, primary_key=True)
    plantao_id = db.Column(
        db.String(36),
        db.ForeignKey("plantoes.id", ondelete="CASCADE"),
        nullable=False,
    )
    tecnico_id = db.Column(
        db.Integer, db.ForeignKey("tecnicos.id"), nullable=False
    )


class PlantaoSupervisor(db.Model):
    __tablename__ = "plantoes_supervisor"
    id = db.Column(
        db.String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    data_inicio = db.Column(db.Date, nullable=False)
    data_fim = db.Column(db.Date, nullable=False)
    supervisor_id = db.Column(db.Integer, db.ForeignKey("supervisores.id"))
    gerado_automaticamente = db.Column(db.Boolean, default=False)
    status = db.Column(
        db.Enum(
            "agendado",
            "realizado",
            "trocado",
            name="status_plantao_supervisor",
        ),
        default="agendado",
        nullable=False,
    )
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)


class Ausencia(db.Model):
    __tablename__ = "ausencias"
    id = db.Column(
        db.String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    tecnico_id = db.Column(
        db.Integer, db.ForeignKey("tecnicos.id"), nullable=True
    )
    supervisor_id = db.Column(
        db.Integer, db.ForeignKey("supervisores.id"), nullable=True
    )
    tipo = db.Column(
        db.Enum("ferias", "folga", name="tipo_ausencia"), nullable=False
    )
    motivo = db.Column(
        db.Enum(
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
            name="motivo_ausencia",
        ),
        nullable=True,
    )
    inicio = db.Column(db.Date, nullable=False)
    fim = db.Column(db.Date, nullable=False)


class RodizioEq(db.Model):
    __tablename__ = "rodizio_eq"
    id = db.Column(db.Integer, primary_key=True)
    data_plantao = db.Column(db.Date, nullable=False, unique=True)
    equipe_id = db.Column(
        db.Integer, db.ForeignKey("equipes.id"), nullable=False
    )
    criado_em = db.Column(db.DateTime, default=datetime.utcnow)

    equipe = db.relationship("Equipe")
