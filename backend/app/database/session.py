"""Sessões de base de dados.

Regra: os serviços fazem `commit()` explícito no fim de cada unidade de trabalho.
A dependência apenas garante rollback/fecho (evita commits implícitos depois da resposta).
"""
from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db(request: Request) -> Iterator[Session]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
