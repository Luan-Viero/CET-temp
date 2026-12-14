from flask import Flask, render_template
from flask_cors import CORS
from flasgger import Swagger
from models import db
from routes.ausencias import ausencias_bp
from routes.dashboard import dashboard_bp
from routes.equipes import equipes_bp
from routes.plantoes import plantoes_bp
from routes.relatorio import relatorio_bp
from routes.supervisores import supervisores_bp
from routes.tecnicos import tecnicos_bp
from sqlalchemy import event
from dotenv import load_dotenv

load_dotenv()

def create_app():
    app = Flask(__name__)
    app.config.from_object("config.Config")

    app.config["SWAGGER"] = {
        "title": "CET API",
        "uiversion": 3,
    }
    Swagger(app)

    CORS(app)
    db.init_app(app)

    with app.app_context():

        @event.listens_for(db.engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            if db.engine.url.drivername == "sqlite":
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

    app.register_blueprint(ausencias_bp, url_prefix="/api")
    app.register_blueprint(dashboard_bp, url_prefix="/api")
    app.register_blueprint(equipes_bp, url_prefix="/api")
    app.register_blueprint(plantoes_bp, url_prefix="/api")
    app.register_blueprint(supervisores_bp, url_prefix="/api")
    app.register_blueprint(tecnicos_bp, url_prefix="/api")
    app.register_blueprint(relatorio_bp, url_prefix="/api")
    
    @app.route("/654efs654ef8")
    def index():
        return render_template("index.html")
    @app.route("/publico")
    def pagina_publica():
        return render_template("index-publico.html")

    with app.app_context():
        db.create_all()

    return app


if __name__ == "__main__":
    app = create_app()
    
    from waitress import serve
    print("🚀 Servidor Flask iniciado automaticamente")
    serve(app, host='0.0.0.0', port=5000, threads=12)