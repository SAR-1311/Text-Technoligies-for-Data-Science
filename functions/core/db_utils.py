import os
from contextlib import contextmanager

import sqlalchemy
from sqlalchemy.pool import QueuePool
from google.cloud.sql.connector import Connector
from typing import Optional
import time
import os

_engine = None
_connector = None


def _init_engine():
    """
    Cloud SQL Postgres connection using Cloud SQL Python Connector + SQLAlchemy pool.
    
    Expected env vars (Firebase secrets):
      - INSTANCE_CONNECTION_NAME   e.g. project:region:instance
      - DB_USER
      - DB_PASS
      - DB_NAME
    """
    global _engine, _connector

    if _engine is not None:
        return _engine

    _connector = Connector()

    # Read from env (Firebase secrets)
    instance_connection_name = os.environ.get("INSTANCE_CONNECTION_NAME") or "dreamscape-f5bcc:europe-west3:dreamscape"
    db_user = os.environ.get("DB_USER") or "postgres"
    db_pass = os.environ.get("DB_PASS") or "HhdKNR?9l^:%Tc=+"
    db_name = "test_db" #or os.environ.get("DB_NAME")

    """
    instance_connection_name = _require_env("INSTANCE_CONNECTION_NAME")
    db_user = _require_env("DB_USER")
    db_pass = _require_env("DB_PASS")
    db_name = _require_env("DB_NAME")
    """

    

    def getconn():
        return _connector.connect(
            instance_connection_name,
            "pg8000",
            user=db_user,
            password=db_pass,
            db=db_name,
        )

    _engine = sqlalchemy.create_engine(
        "postgresql+pg8000://",
        creator=getconn,
        poolclass=QueuePool,
        pool_size=5,
        max_overflow=2,
        pool_timeout=30,
        pool_recycle=1800,
        pool_pre_ping=True,
    )

    return _engine


@contextmanager
def db_connection():
    engine = _init_engine()
    conn = engine.raw_connection()

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def db_cursor():
    with db_connection() as conn:
        cur = conn.cursor()
        try:
            yield cur
        finally:
            cur.close()
