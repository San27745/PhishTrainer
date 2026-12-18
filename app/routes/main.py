from flask import Blueprint, jsonify, render_template, current_app
from app.db import test_db_connection, get_db_connection
from app.utils.modules import FRAUD_CATEGORY_MAP, FRAUD_CATEGORY_BADGES

main_bp = Blueprint("main", __name__)

@main_bp.get("/")
def home():
    """Public PhishTrainer homepage: Free learning modules, awareness videos, and cyber safety info."""
    modules = []
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT module_id, title, slug, fraud_category, short_description,
                   estimated_minutes, youtube_url, visibility, status
            FROM learning_modules
            WHERE status = 'published' AND visibility = 'public'
            ORDER BY module_id ASC
            LIMIT 6
            """
        )
        modules = cursor.fetchall()
    except Exception as exc:
        current_app.logger.warning(f"Error loading public homepage modules: {exc}")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return render_template(
        "index.html",
        modules=modules,
        category_map=FRAUD_CATEGORY_MAP,
        category_badges=FRAUD_CATEGORY_BADGES,
        layout_mode="public"
    )

@main_bp.get("/health")
def health():
    return jsonify({"application": "PhishTrainer", "status": "running"})

@main_bp.get("/health/database")
def database_health():
    result = test_db_connection()
    return jsonify(result), (200 if result["ok"] else 503)
