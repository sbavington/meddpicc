# path: meddpicc/app.py
from __future__ import annotations
import os
from flask import Flask
from .config import Config
from .extensions import db, migrate
from .deals.routes import bp as deals_bp
from .cli import register_cli

def create_app(config_object: type[Config] | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_object or Config())

    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        os.makedirs(app.instance_path, exist_ok=True)
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(app.instance_path, 'meddpicc.sqlite')}"

    db.init_app(app)
    migrate.init_app(app, db)

    app.register_blueprint(deals_bp)
    register_cli(app)

    @app.route("/")
    def index():  # redirect without extra dependency
        return "<script>window.location='/deals'</script>"

    return app
