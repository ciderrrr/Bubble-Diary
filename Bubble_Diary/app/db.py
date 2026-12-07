from contextlib import contextmanager

import mysql.connector
from flask import current_app, g


def connection():
    if "db" not in g:
        config = current_app.config
        g.db = mysql.connector.connect(
            host=config["DB_HOST"],
            port=config["DB_PORT"],
            database=config["DB_NAME"],
            user=config["DB_USER"],
            password=config["DB_PASSWORD"],
            charset="utf8mb4",
            collation="utf8mb4_0900_ai_ci",
            time_zone="+00:00",
            autocommit=True,
            connection_timeout=5,
        )
    return g.db


def close(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def one(sql, params=()):
    with connection().cursor(dictionary=True, buffered=True) as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()


def rows(sql, params=()):
    with connection().cursor(dictionary=True) as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def execute(sql, params=()):
    with connection().cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.rowcount, cursor.lastrowid


def insert_many(sql, params):
    if params:
        with connection().cursor() as cursor:
            cursor.executemany(sql, params)


@contextmanager
def atomic():
    conn = connection()
    conn.start_transaction()
    try:
        yield
        conn.commit()
    except Exception:
        if conn.is_connected():
            conn.rollback()
        raise
