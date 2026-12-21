from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from backend.app.core.config import settings


# Build the database connection string
conninfo = make_conninfo(
    dbname=settings.postgres_db,
    user=settings.postgres_user,
    password=settings.postgres_password,
    host=settings.postgres_host,
    port=settings.postgres_port,
)


# Initialize the connection pool
pool = ConnectionPool(
    conninfo=conninfo,
    min_size=settings.db_pool_min_size,
    max_size=settings.db_pool_max_size,
    timeout=settings.db_pool_timeout,
    kwargs={"row_factory": dict_row},
    open=False,
)


def create_pool():
    return ConnectionPool(
        conninfo=conninfo,
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        timeout=settings.db_pool_timeout,
        kwargs={"row_factory": dict_row},
        open=False,
    )


pool = create_pool()


def open_pool():
    global pool

    # Create a fresh pool for each lifecycle
    pool = create_pool()
    pool.open(wait=True, timeout=5)


def close_pool():
    # Release database connections
    pool.close()


def check_database(timeout: float | None = None) -> bool:

    if timeout is None:

        with pool.connection() as conn:

            result = conn.execute(
                "SELECT 1 AS healthy"
            ).fetchone()

            return result["healthy"] == 1

    with pool.connection(timeout=timeout) as conn:

        statement_timeout = max(
            1,
            int(timeout * 1000),
        )

        # Apply a transaction-local statement timeout.
        conn.execute(
            "SELECT set_config('statement_timeout', %s, true)",
            (f"{statement_timeout}ms",),
        )

        result = conn.execute(
            "SELECT 1 AS healthy"
        ).fetchone()

        return result["healthy"] == 1