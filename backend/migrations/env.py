from alembic import context
from database import engine, metadata


def migrate(connection):
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()


provided = context.config.attributes.get("connection")
if provided is None:
    with engine.begin() as conn:
        migrate(conn)
else:
    migrate(provided)
