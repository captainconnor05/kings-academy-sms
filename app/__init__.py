import mimetypes
import os
from datetime import date

import click
from flask import Flask, current_app, render_template

from config import Config, INSTANCE_DIR

from app.extensions import csrf, db, login_manager

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")


def _bootstrap_admin(app):
    from app.models import User

    if User.query.count():
        return
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not email or not password:
        app.logger.warning("No users exist. Set ADMIN_EMAIL and ADMIN_PASSWORD to create one.")
        return
    admin = User(
        name=os.environ.get("ADMIN_NAME", "Administrator"),
        email=email,
        role="admin",
    )
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    app.logger.info("Created initial admin account for %s", email)


def create_app(config_class=Config):
    base_dir = os.path.abspath(os.path.dirname(__file__))
    app = Flask(
        __name__,
        instance_path=str(INSTANCE_DIR),
        instance_relative_config=False,
        template_folder=os.path.join(base_dir, "templates"),
        static_folder=os.path.join(base_dir, "static"),
    )
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from app.blueprints.academics import academics_bp
    from app.blueprints.admin import admin_bp
    from app.blueprints.attendance import attendance_bp
    from app.blueprints.auth import auth_bp
    from app.blueprints.content import content_bp
    from app.blueprints.fees import fees_bp
    from app.blueprints.public import public_bp
    from app.blueprints.results import results_bp
    from app.blueprints.staff import staff_bp
    from app.blueprints.students import students_bp

    for blueprint in (
        public_bp,
        auth_bp,
        admin_bp,
        students_bp,
        staff_bp,
        academics_bp,
        attendance_bp,
        results_bp,
        fees_bp,
        content_bp,
    ):
        app.register_blueprint(blueprint)

    with app.app_context():
        try:
            db.create_all()
            _bootstrap_admin(app)
        except Exception:
            app.logger.exception("Database initialisation failed; check DATABASE_URL")

    @app.template_global()
    def page_url(page):
        from flask import request, url_for

        args = request.args.to_dict(flat=True)
        args["page"] = page
        return url_for(request.endpoint, **args)

    @app.template_filter("money")
    def money_filter(value):
        try:
            amount = float(value or 0)
        except (TypeError, ValueError):
            amount = 0.0
        return f"{app.config['CURRENCY_SYMBOL']} {amount:,.2f}"

    @app.template_filter("datefmt")
    def datefmt_filter(value, fmt="%d %b %Y"):
        if not value:
            return "—"
        return value.strftime(fmt)

    @app.template_filter("datetimefmt")
    def datetimefmt_filter(value, fmt="%d %b %Y, %I:%M %p"):
        if not value:
            return "—"
        return value.strftime(fmt)

    @app.context_processor
    def inject_globals():
        current_term = None
        try:
            from app.models import Term

            current_term = Term.query.filter_by(current=True).first()
        except Exception:
            current_app.logger.exception("Could not load the current term")
            current_term = None

        from app.site_settings import load_settings

        school = load_settings()
        return {
            "school": school,
            "current_term": current_term,
            "today": date.today(),
            "current_year": date.today().year,
        }

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        current_app.logger.exception("Unhandled server error: %s", error)
        detail = repr(getattr(error, "original_exception", error))
        return render_template("errors/500.html", error_detail=detail), 500

    @app.cli.command("init-db")
    def init_db_command():
        """Create the database tables."""
        db.create_all()
        click.echo("Database tables created.")

    @app.cli.command("seed")
    @click.option("--reset", is_flag=True, help="Drop all tables and rebuild demo data.")
    def seed_command(reset):
        """Load demonstration data for the school."""
        from app.seed import seed_database

        created = seed_database(reset=reset)
        if created:
            click.echo("Demo data loaded successfully.")
            click.echo("Admin:   admin@kingsacademy.edu.gh / Admin@123")
            click.echo("Teacher: teacher@kingsacademy.edu.gh / Teacher@123")
        else:
            click.echo("Database already contains data. Use --reset to rebuild it.")

    @app.cli.command("create-admin")
    @click.option("--name", prompt=True)
    @click.option("--email", prompt=True)
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin_command(name, email, password):
        """Create an administrator account."""
        from app.models import User

        if User.query.filter_by(email=email.lower().strip()).first():
            click.echo("A user with that email already exists.")
            return
        user = User(name=name, email=email.lower().strip(), role="admin")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        click.echo(f"Administrator {email} created.")

    return app
