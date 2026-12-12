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

