
from sqlalchemy import text


def test_database_connection(db_session):
    result = db_session.execute(text("SELECT 1"))

    assert result.scalar_one() == 1


def test_database_name(db_session):
    result = db_session.execute(
        text("SELECT current_database()")
    )

    assert result.scalar_one() == "nexora_test_db"
