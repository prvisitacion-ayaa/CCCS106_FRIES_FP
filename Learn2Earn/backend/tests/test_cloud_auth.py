"""Cloud JWT logout revocation tests."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.security import create_access_token
from app.dependencies import get_db
from app.main import app
from app.models.base import Base
from app.models.user import User


@pytest.fixture
def authenticated_api(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'cloud_auth.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = SessionLocal()
    user = User(
        full_name="Cloud Student",
        email="cloud@my.cspc.edu.ph",
        password_hash="test-hash",
        salt="test-salt",
        role="student",
        is_active=True,
        email_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.role)

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app), token
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_logout_revokes_bearer_token(authenticated_api):
    client, token = authenticated_api
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

    logout = client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 204

    rejected = client.get("/api/v1/auth/me", headers=headers)
    assert rejected.status_code == 401
