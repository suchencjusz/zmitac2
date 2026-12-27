import os
from datetime import datetime

from config import Config, TestConfig
from extensions import db, ensure_admin_user, init_db, login_manager
from flask import Flask, flash, render_template, request
from flask_wtf.csrf import CSRFProtect
from models.models import Player
from werkzeug.middleware.proxy_fix import ProxyFix


def is_snow_season(now: datetime) -> bool:
    # snieg co roku od 6.12 do 31.12
    return now.month == 12 and now.day >= 6


def create_app(config: Config) -> Flask:
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
        static_url_path="/static",
    )

    CSRFProtect(app)

    # json w API: polskie znaki i kolejnosc pol bez zmian
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    app.jinja_env.policies["json.dumps_kwargs"] = {"sort_keys": False}

    #
    # config & patch for tests
    #
    app.config.update(
        SECRET_KEY=config.SECRET_KEY.get_secret_value(),
        SQLALCHEMY_DATABASE_URI=config.DATABASE_URL,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        PERMANENT_SESSION_LIFETIME=config.get_session_lifetime(),
        SESSION_COOKIE_SECURE=not config.TESTING,  # ciasteczko sesji tylko po https
        SESSION_COOKIE_SAMESITE="Lax",
        DEBUG=config.DEBUG,
        WTF_CSRF_ENABLED=config.WTF_CSRF_ENABLED,
    )

    # za Cloudflare Tunnel aplikacja widzi http, a przegladarka https (potrzebne m.in. dla WebAuthn)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)

    #
    # basic flask and db
    #
    db.init_app(app)
    init_db(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Zaloguj się aby uzyskać dostęp."
    login_manager.login_message_category = "warning"

    #
    # flask-login user loader
    #
    @login_manager.user_loader
    def load_user(id):
        return Player.query.get(int(id))

    #
    # admin user - deafult
    #
    with app.app_context():
        ensure_admin_user()

    #
    # blueprints
    #
    from routes.admin_bp import admin_bp
    from routes.api_bp import api_bp
    from routes.auth_bp import auth_bp
    from routes.index_bp import index_bp
    from routes.info_bp import info_bp
    from routes.judge_bp import judge_bp
    from routes.match_bp import match_bp
    from routes.player_bp import player_bp
    from routes.webauthn_bp import webauthn_bp

    app.register_blueprint(index_bp, url_prefix="/")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(info_bp, url_prefix="/info")
    app.register_blueprint(judge_bp, url_prefix="/judge")
    app.register_blueprint(player_bp, url_prefix="/player")
    app.register_blueprint(match_bp, url_prefix="/match")
    app.register_blueprint(webauthn_bp, url_prefix="/webauthn")

    #
    # deafault routes
    #
    # @app.route("/")
    # def index():
    #     return render_template("index.html")

    @app.route("/test_flash")
    def test_flash():
        flash("Test flash message", "success")
        return render_template("index.html")

    @app.context_processor
    def inject_snow():
        return {"snow": is_snow_season(datetime.now(config.get_timezone()))}

    @app.errorhandler(404)
    def not_found_error(error):
        if request.path.startswith("/api/"):
            return {"error": "Nie ma takiego adresu"}, 404
        return render_template("errors/404.html"), 404

    @app.teardown_appcontext
    def shutdown_session(exception=None):
        db.session.remove()

    return app


app = create_app(TestConfig()) if os.getenv("TESTING") == "True" else create_app(Config())
