"""Provision the local disposable Compose database. Never used with hosted credentials."""

from app.provision import check_runtime, provision
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url


def bootstrap(owner_url, password, worker_password):
    url = make_url(owner_url)
    if url.database != "loreact_local" or url.host not in {"db", "127.0.0.1"} or url.query:
        raise RuntimeError("Expected a dedicated local environment")
    owner = create_engine(url, hide_parameters=True)
    try:
        with owner.begin() as con:
            provision(con)
            with con.connection.driver_connection.cursor() as cursor:
                for role, key in (("api", password), ("worker", worker_password)):
                    name = "b01_local_" + role
                    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (name,))
                    operation = "ALTER" if cursor.fetchone() else "CREATE"
                    cursor.execute(
                        sql.SQL(
                            operation
                            + " ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD {}"
                        ).format(sql.Identifier(name), sql.Literal(key))
                    )
                    cursor.execute(
                        sql.SQL("GRANT {} TO {}").format(
                            sql.Identifier("loreact_" + role), sql.Identifier(name)
                        )
                    )
    finally:
        owner.dispose()
    runtime = create_engine(url.set(username="b01_local_api", password=password))
    try:
        with runtime.connect() as conn:
            check_runtime(conn)
    finally:
        runtime.dispose()
