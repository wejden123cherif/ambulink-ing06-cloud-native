import os

import psycopg
from psycopg.rows import dict_row


def connect() -> psycopg.Connection:
    """Open one short-lived connection using environment-based settings."""
    connection_options = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "ambulink"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "connect_timeout": 3,
        "row_factory": dict_row,
        "sslmode": os.getenv("DB_SSLMODE", "prefer"),
    }
    sslrootcert = os.getenv("DB_SSLROOTCERT")
    if sslrootcert:
        connection_options["sslrootcert"] = sslrootcert

    return psycopg.connect(**connection_options)
