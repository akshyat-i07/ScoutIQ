import os

from sqlalchemy import create_engine, make_url
from sqlalchemy.engine import URL


def database_url(variable: str = "SCOUTIQ_DATABASE_URL") -> URL:
    value = os.environ.get(variable)
    if not value:
        raise RuntimeError(f"Set {variable} to a PostgreSQL connection URL.")
    url = make_url(value)
    if url.drivername != "postgresql+psycopg":
        raise ValueError(f"{variable} must use the postgresql+psycopg driver.")
    return url


def database_engine(variable: str = "SCOUTIQ_DATABASE_URL"):
    return create_engine(database_url(variable), pool_pre_ping=True, hide_parameters=True)
