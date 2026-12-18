from flask import Flask, session
from flask_wtf.csrf import CSRFProtect
from config import Config
from app.db import close_db, ensure_schema_updates, get_db_connection

csrf = CSRFProtect()


def create_app():

    app = Flask(__name__)
    app.config.from_object(Config)

    csrf.init_app(app)
    app.teardown_appcontext(close_db)

    with app.app_context():
        ensure_schema_updates()

    @app.context_processor
    def inject_notification_badge():
        uid = session.get("user_id")
        if not uid:
            return {"unread_notifications_count": 0}
        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT COUNT(*) FROM notifications WHERE user_id = %s AND is_read = 0",
                (uid,),
            )
            row = cursor.fetchone()
            return {"unread_notifications_count": int(row[0] or 0) if row else 0}
        except Exception:
            return {"unread_notifications_count": 0}
        finally:
            if cursor:
                cursor.close()
            if conn and conn.is_connected():
                conn.close()

    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.modules import modules_bp
    from app.routes.quizzes import quizzes_bp
    from app.routes.analyzer import analyzer_bp
    from app.routes.campaigns import campaigns_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(modules_bp)
    app.register_blueprint(quizzes_bp)
    app.register_blueprint(analyzer_bp)
    app.register_blueprint(campaigns_bp)

    return app
