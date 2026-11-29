import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.config import Settings
from app.main import create_app

HEADERS = {"Origin": "http://127.0.0.1:6201", "X-Maban-Request": "1"}


def seed_legacy_family(app, owner_id):
    """Seed a family on a migration revision from before the archive column."""
    family_id = uuid4()
    with app.state.engine.begin() as db:
        db.execute(text(
            "INSERT INTO families.families (id, owner_id, name, created_at) "
            "VALUES (:family, :owner, 'خانوادهٔ ما', now())"
        ), {"family": family_id, "owner": owner_id})
        db.execute(text(
            "INSERT INTO families.memberships (id, family_id, user_id, joined_at) "
            "VALUES (:id, :family, :owner, now())"
        ), {"id": uuid4(), "family": family_id, "owner": owner_id})
    return family_id


@pytest.fixture
def app(monkeypatch, request):
    url = make_url(
        os.getenv(
            "MABAN_TEST_DATABASE_URL", "postgresql+psycopg://maban:maban_local@127.0.0.1:54339/maban_test"
        )
    )
    if not url.database or not url.database.endswith("_test"):
        pytest.fail("Tests require a dedicated database whose name ends in _test")
    # Each test owns a database so fixed module schemas cannot overlap.
    database_name = "maban_" + uuid4().hex + "_test"
    engine = create_engine(url, isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{database_name}"'))
    scoped_url = url.set(database=database_name).render_as_string(hide_password=False)
    settings = Settings(environment="test", database_url=scoped_url, secret_key="test-secret-" + "x" * 40)
    monkeypatch.setenv("MABAN_DATABASE_URL", scoped_url)
    monkeypatch.setenv("MABAN_ENVIRONMENT", "test")
    monkeypatch.setenv("MABAN_SECRET_KEY", settings.secret_key)
    application = None
    try:
        command.upgrade(Config("alembic.ini"), getattr(request, "param", "head"))
        application = create_app(settings)
        yield application
    finally:
        if application is not None:
            application.state.engine.dispose()
        with engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{database_name}" WITH (FORCE)'))
        engine.dispose()


@pytest.fixture
def client(app):
    with TestClient(app, headers=HEADERS) as client:
        yield client


@pytest.fixture
def before_signup_gifts(app):
    """Historical migration scenarios use registrations made before gift eligibility existed."""
    app.state.on_user_registered = None
    app.state.on_family_member_joined = None
