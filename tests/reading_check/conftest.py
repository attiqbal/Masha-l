import pytest

from mashal.reading_check.sample import seed


@pytest.fixture
def db(app):
    with app.state.sessionmaker() as session:
        yield session


@pytest.fixture
def seeded(db):
    seed(db)
    return db
