from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings
from app.core.database import Base

# Import every model module here so autogenerate can see all tables.
from app.modules.admin import models as _admin_models  # noqa: F401
from app.modules.addresses import models as _address_models  # noqa: F401
from app.modules.cart import models as _cart_models  # noqa: F401
from app.modules.coupons import models as _coupon_models  # noqa: F401
from app.modules.auth import models as _auth_models  # noqa: F401
from app.modules.catalog import models as _catalog_models  # noqa: F401
from app.modules.favourites import models as _favourite_models  # noqa: F401
from app.modules.inventory import models as _inventory_models  # noqa: F401
from app.modules.menus import models as _menu_models  # noqa: F401
from app.modules.delivery import models as _delivery_models  # noqa: F401
from app.modules.notifications import models as _notification_models  # noqa: F401
from app.modules.platform import models as _platform_models  # noqa: F401
from app.modules.orders import models as _order_models  # noqa: F401
from app.modules.restaurant_staff import models as _staff_models  # noqa: F401
from app.modules.restaurants import models as _restaurant_models  # noqa: F401
from app.modules.users import models as _users_models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Single source of truth for the connection string. "%" must be escaped for configparser.
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Emit SQL to stdout without connecting to the database."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Apply migrations against the configured database."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
