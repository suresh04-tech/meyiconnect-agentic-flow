import psycopg2
import psycopg2.extras
from contextlib import contextmanager
from typing import Generator

from config import get_settings

settings = get_settings()


def get_connection():
    """Return a new psycopg2 connection."""
    return psycopg2.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password,
        dbname=settings.postgres_db,
        cursor_factory=psycopg2.extras.RealDictCursor,
    )


@contextmanager
def db_cursor() -> Generator:
    """Context manager yielding a cursor with auto-commit / rollback."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
