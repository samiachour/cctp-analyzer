import sqlite3

from core.database import init_db


def test_init_db_applies_all_migrations_in_new_data_directory(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("CCTP_DATA_DIR", str(tmp_path))

    init_db()

    with sqlite3.connect(tmp_path / "cctp_analyzer.db") as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        revision = connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()
    assert {
        "users",
        "projects",
        "documents",
        "document_sections",
        "analyses",
        "requirements",
        "risks",
        "compliance_items",
    }.issubset(tables)
    assert revision is not None
