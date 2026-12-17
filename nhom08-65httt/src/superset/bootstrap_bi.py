"""Idempotently register the read-only CafeFlow BI database and analyst user in Superset."""

import os
from urllib.parse import quote_plus

from superset.app import create_app

BI_DATABASE_NAME = "CafeFlow PostgreSQL (BI Read-Only)"


def ensure_bi_database(db_session) -> None:
    bi_user = os.environ.get("SUPERSET_BI_DB_USER", "cafeflow_bi_ro")
    bi_password = os.environ.get("SUPERSET_BI_DB_PASSWORD", "")
    if not bi_password:
        print("SUPERSET_BI_DB_PASSWORD is unset; skipping CafeFlow BI database registration.")
        return

    from superset.models.core import Database

    db_host = os.environ.get("SUPERSET_BI_DB_HOST", "db")
    db_port = os.environ.get("SUPERSET_BI_DB_PORT", "5432")
    db_name = os.environ.get("POSTGRES_DB", "cafeflow")
    sqlalchemy_uri = (
        f"postgresql+psycopg2://{quote_plus(bi_user)}:{quote_plus(bi_password)}"
        f"@{db_host}:{db_port}/{quote_plus(db_name)}"
    )

    database = (
        db_session.query(Database)
        .filter(Database.database_name == BI_DATABASE_NAME)
        .one_or_none()
    )
    if database is None:
        database = Database(database_name=BI_DATABASE_NAME)
        db_session.add(database)
        action = "Created"
    else:
        action = "Updated"

    database.set_sqlalchemy_uri(sqlalchemy_uri)
    database.expose_in_sqllab = True
    database.allow_run_async = False
    database.allow_ctas = False
    database.allow_cvas = False
    database.allow_dml = False
    database.allow_file_upload = False
    db_session.commit()
    print(f"{action} Superset BI database '{BI_DATABASE_NAME}'.")


def ensure_analyst_user(security_manager) -> None:
    username = os.environ.get("SUPERSET_ANALYST_USERNAME", "")
    password = os.environ.get("SUPERSET_ANALYST_PASSWORD", "")
    if not username or not password:
        return

    email = os.environ.get("SUPERSET_ANALYST_EMAIL") or f"{username}@cafeflow.local"
    first_name = os.environ.get("SUPERSET_ANALYST_FIRST_NAME", "CafeFlow")
    last_name = os.environ.get("SUPERSET_ANALYST_LAST_NAME", "BI Analyst")

    if security_manager.find_user(username=username) is None:
        alpha_role = security_manager.find_role("Alpha")
        sql_lab_role = security_manager.find_role("sql_lab")
        roles = [role for role in (alpha_role, sql_lab_role) if role is not None]
        security_manager.add_user(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=email,
            role=roles,
            password=password,
        )
        print(f"Created Superset BI analyst user '{username}' (Alpha + sql_lab).")
    else:
        print(f"Superset BI analyst user '{username}' already exists; skipping creation.")


def main() -> None:
    flask_app = create_app()
    with flask_app.app_context():
        from superset import db

        ensure_bi_database(db.session)
        ensure_analyst_user(flask_app.appbuilder.sm)


if __name__ == "__main__":
    main()
