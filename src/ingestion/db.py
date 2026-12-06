import psycopg

from ingestion.config import DatabaseConfig


def connect(db: DatabaseConfig) -> psycopg.Connection:
    return psycopg.connect(
        host=db.host,
        port=db.port,
        dbname=db.name,
        user=db.user,
        password=db.password,
        connect_timeout=10,
    )
