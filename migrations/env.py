from alembic import context

from scoutiq_db.config import database_engine, database_url
from scoutiq_db.models import Base


def run(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(
        url=database_url(), target_metadata=Base.metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    shared_connection = context.config.attributes.get("connection")
    if shared_connection is not None:
        run(shared_connection)
    else:
        engine = database_engine()
        try:
            with engine.connect() as connection:
                run(connection)
        finally:
            engine.dispose()
