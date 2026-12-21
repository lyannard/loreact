from alembic import context
from sqlalchemy import create_engine

from app.config import Settings
from app.models import Base


def run():
    # Offline runs set all fields explicitly. Never mix a personal .env into fixtures.
    import os

    settings = (
        Settings(_env_file=None)
        if os.getenv("APP_ENV") == "test"
        or os.getenv("SUPABASE_URL") == "https://offline.invalid"
        else Settings()
    )
    url=settings.database_url
    if settings.app_env=="production":
        url=os.environ["MIGRATION_DATABASE_URL"]
        if url==settings.database_url or not url.startswith("postgresql+psycopg://"):
            raise RuntimeError("Provide the separate PostgreSQL migration owner URL")
    if context.is_offline_mode():
        context.configure(
            url=url,
            target_metadata=Base.metadata,
            literal_binds=True,
            version_table="loreact_alembic_version",
        )
        with context.begin_transaction():
            context.run_migrations()
    else:
        engine = create_engine(url)
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=Base.metadata,
                version_table="loreact_alembic_version",
            )
            with context.begin_transaction():
                context.run_migrations()
        engine.dispose()


run()
