"""SQLAlchemy engine and session helpers shared by every service."""

from __future__ import annotations

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str):
    connect_args = {}
    kwargs = {"pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 30
        kwargs["pool_pre_ping"] = False
        kwargs["poolclass"] = NullPool
    return create_engine(database_url, connect_args=connect_args, **kwargs)


def make_session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def check_database(engine) -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
