import pytest
from fastapi.testclient import TestClient

from mashal.config import Settings
from mashal.core.demo import create_demo_school
from mashal.main import create_app


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path, secret_key="test-secret")


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app, follow_redirects=False) as c:
        yield c


@pytest.fixture
def db(app):
    with app.state.sessionmaker() as session:
        yield session


@pytest.fixture
def demo(db):
    school = create_demo_school(db)
    db.commit()
    return school
