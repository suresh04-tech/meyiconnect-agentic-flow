#!/usr/bin/env python3
"""Initialize the PostgreSQL database schema."""

import psycopg2
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import get_settings

settings = get_settings()

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "..", "db", "schema.sql")


def init_db():
    print(f"Connecting to PostgreSQL at {settings.postgres_host}:{settings.postgres_port}...")
    conn = psycopg2.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password,
        dbname=settings.postgres_db,
    )

    with open(SCHEMA_PATH, "r") as f:
        schema_sql = f.read()

    cursor = conn.cursor()
    cursor.execute(schema_sql)
    conn.commit()
    cursor.close()
    conn.close()
    print("✅ Database schema initialised successfully.")


if __name__ == "__main__":
    init_db()
