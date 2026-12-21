from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from .models import PRIVATE_SCHEMA


def make_database(url: str):
    options = {'pool_pre_ping': True}
    if url.startswith('sqlite'):
        options['connect_args'] = {'check_same_thread': False}
        options['execution_options'] = {'schema_translate_map': {PRIVATE_SCHEMA: None}}
    engine = create_engine(url, **options)
    if engine.dialect.name == 'sqlite':
        @event.listens_for(engine, 'connect')
        def enable_foreign_keys(connection, _):
            connection.execute('PRAGMA foreign_keys=ON')
    return engine, sessionmaker(engine, expire_on_commit=False)
