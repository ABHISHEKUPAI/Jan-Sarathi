
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.base import Base
from app.modules.auth.models import User  # noqa: F401
from app.modules.cases.models import Case, Message  # noqa: F401
from app.modules.complaints.models import (  # noqa: F401
    CitizenNotification,
    Complaint,
    ComplaintEvent,
    OfficialAccountabilityNotice,
)
from app.modules.jurisdiction.models import (  # noqa: F401
    Authority,
    AuthorityResponsibility,
    ComplaintChannel,
    Jurisdiction,
)
from app.modules.knowledge.models import (  # noqa: F401
    DocumentChunk,
    GovernmentDocument,
)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# SQLAlchemy metadata containing our application tables.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations without creating a live DB connection."""

    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations using a live DB connection."""

    connectable = create_engine(
        settings.database_url,
        poolclass=NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
