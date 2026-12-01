"""UniHub backend application factory."""
from __future__ import annotations

from flask import Flask

from .config import get_config
from .core.errors import register_error_handlers
from .extensions import db, migrate


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY no está definida. Revisa el archivo .env (ver .env.example).")
    app.json.ensure_ascii = False  # Spanish copy in responses stays readable.
    app.json.sort_keys = False

    proxies = app.config["TRUSTED_PROXIES"]
    if proxies:
        # Behind a reverse proxy: trust X-Forwarded-* from that many hops (real client IP, https).
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxies, x_proto=proxies, x_host=proxies)

    db.init_app(app)
    from . import models  # noqa: F401  (registers every table on the metadata)

    migrate.init_app(app, db, directory="migrations", compare_type=True)

    from .auth.sessions import register_session_loader
    from .cli import register_cli
    from .routes import register_routes

    register_error_handlers(app)
    register_session_loader(app)
    register_routes(app)
    register_cli(app)
    return app
