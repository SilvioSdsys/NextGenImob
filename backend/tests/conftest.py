"""Pytest fixtures para testes do backend."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.base import Base


@pytest.fixture(scope="function")
def test_tenant():
    """Tenant de teste (id=1) para isolamento."""
    return {"id": 1, "name": "Test Tenant"}


@pytest.fixture(scope="function")
def db_session(test_tenant):
    """Sessão SQLAlchemy em memória para testes."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
