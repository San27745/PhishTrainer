import mysql.connector
from mysql.connector import Error, pooling
from flask import current_app, g

_pool = None


def get_db_pool():
    """Lazily initialize and return the MySQL connection pool."""
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="phishtrainer_pool",
            pool_size=5,
            pool_reset_session=True,
            host=current_app.config["DB_HOST"],
            port=current_app.config["DB_PORT"],
            user=current_app.config["DB_USER"],
            password=current_app.config["DB_PASSWORD"],
            database=current_app.config["DB_NAME"],
            connection_timeout=10,
        )
    return _pool


def get_db():
    """Return a database connection bound to the current Flask request context (g)."""
    if "db" not in g:
        try:
            g.db = get_db_pool().get_connection()
        except Error:
            # Fallback to direct connection if pool is temporarily exhausted
            g.db = get_db_connection()
    return g.db


def close_db(e=None):
    """Close and return the connection to the pool at request teardown."""
    db = g.pop("db", None)
    if db is not None and db.is_connected():
        db.close()


def get_db_connection():
    """Direct standalone connection helper with automatic app/config fallback."""
    try:
        host = current_app.config["DB_HOST"]
        port = current_app.config["DB_PORT"]
        user = current_app.config["DB_USER"]
        password = current_app.config["DB_PASSWORD"]
        database = current_app.config["DB_NAME"]
    except RuntimeError:
        from config import Config
        host = Config.DB_HOST
        port = Config.DB_PORT
        user = Config.DB_USER
        password = Config.DB_PASSWORD
        database = Config.DB_NAME

    return mysql.connector.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
        connection_timeout=5,
    )


def ensure_schema_updates():
    """Idempotently add missing columns/tables for video progress, Hindi videos, notifications, preferences, and password resets."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        db_name = current_app.config["DB_NAME"]

        def _get_cols(table_name: str):
            cursor.execute(
                """
                SELECT COLUMN_NAME
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                """,
                (db_name, table_name),
            )
            return {row[0] for row in cursor.fetchall()}

        # 1. module_progress video tracking columns
        mp_cols = _get_cols("module_progress")
        if "video_completed" not in mp_cols:
            cursor.execute(
                "ALTER TABLE module_progress ADD COLUMN video_completed TINYINT(1) NOT NULL DEFAULT 0 AFTER progress_status"
            )
        if "video_watched_seconds" not in mp_cols:
            cursor.execute(
                "ALTER TABLE module_progress ADD COLUMN video_watched_seconds INT UNSIGNED NOT NULL DEFAULT 0 AFTER video_completed"
            )
        if "video_duration_seconds" not in mp_cols:
            cursor.execute(
                "ALTER TABLE module_progress ADD COLUMN video_duration_seconds INT UNSIGNED NOT NULL DEFAULT 0 AFTER video_watched_seconds"
            )

        # 2. learning_modules Hindi video URL column
        lm_cols = _get_cols("learning_modules")
        if "youtube_url_hindi" not in lm_cols:
            cursor.execute(
                "ALTER TABLE learning_modules ADD COLUMN youtube_url_hindi VARCHAR(500) NULL AFTER youtube_url"
            )

        # 3. notifications is_read column
        notif_cols = _get_cols("notifications")
        if "is_read" not in notif_cols:
            cursor.execute(
                "ALTER TABLE notifications ADD COLUMN is_read TINYINT(1) NOT NULL DEFAULT 0 AFTER message"
            )

        # 4. user_email_preferences preferred_language column
        pref_cols = _get_cols("user_email_preferences")
        if "preferred_language" not in pref_cols:
            cursor.execute(
                "ALTER TABLE user_email_preferences ADD COLUMN preferred_language ENUM('en','hi') NOT NULL DEFAULT 'en' AFTER new_module_announcements"
            )

        # 5. password_resets table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS password_resets (
                reset_id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                user_id BIGINT UNSIGNED NOT NULL,
                token VARCHAR(128) NOT NULL UNIQUE,
                expires_at DATETIME NOT NULL,
                used_at DATETIME NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_reset_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            ) ENGINE=InnoDB
            """
        )

        connection.commit()
    except Error:
        pass
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def test_db_connection():
    connection = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT DATABASE(), VERSION()")
        row = cursor.fetchone()
        cursor.close()
        return {"ok": True, "database": row[0], "server_version": row[1]}
    except Error as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        if connection and connection.is_connected():
            connection.close()

