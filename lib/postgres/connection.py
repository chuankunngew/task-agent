import logging
import os
import threading
from collections.abc import Generator
from contextlib import contextmanager
from dotenv import load_dotenv

import psycopg
from psycopg import errors as pg_errors

from sqlalchemy import create_engine, text
from sqlalchemy import exc as sa_exc
from sqlalchemy.engine import URL, Engine
from sqlalchemy.orm import Session, sessionmaker

from tenacity import (
    retry, retry_if_exception_type, wait_random_exponential, stop_after_attempt, before_sleep_log
)

load_dotenv()

logger = logging.getLogger(__name__)

class DatabaseError(Exception):
    """Base error for the data layer."""

class TransientDatabaseError(DatabaseError):
    """Safe to retry the whole transaction (deadlock, serialization failure, connection blip etc.)"""

class DatabaseUnavailable(TransientDatabaseError): ...
class DuplicateError(DatabaseError): ...
class ForeignKeyError(DatabaseError): ...
class NotFoundError(DatabaseError): ...

class PgDatabase():

    def __init__(self, pool_size: int = 5, max_overflow: int = 5, url: URL | None = None):
        self._pool_size = pool_size
        self._max_overflow = max_overflow
        self._url = url

        self._engine: Engine | None = None
        self._session_factory: sessionmaker[Session] | None = None
        self._lock = threading.Lock()

        self._url = URL.create(
            "postgresql+psycopg",
            username=os.environ.get("DB_USER"),
            password=os.environ.get("DB_PASSWORD"),
            host=os.environ.get("DB_HOST", "localhost"),
            port=int(os.environ.get("DB_PORT", "5432")),
            database=os.environ.get("DB_NAME"),
        )

    @staticmethod
    def _url_from_env() -> URL:
        try:
            return URL.create(
                "postgresql+psycopg",
                username=os.environ.get("DB_USER"),
                password=os.environ.get("DB_PASSWORD"),
                host=os.environ.get("DB_HOST", "localhost"),
                port=int(os.environ.get("DB_PORT", "5432")),
                database=os.environ.get("DB_NAME"),
            )
        except KeyError as e:
            raise DatabaseError(f"Missing required environment variable: {e.args[0]}") from e

    def init_engine(self) -> None:
        with self._lock:
            if self._engine is not None:
                return

            engine = create_engine(
                self._url or self._url_from_env(),
                pool_size=self._pool_size,
                max_overflow=self._max_overflow,
                pool_timeout=5,
                pool_recycle=1800,
                pool_pre_ping=True,
                connect_args={"connect_timeout": 5, "options": "-c statement_timeout=5000"},
            )

            try:
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
            except sa_exc.SQLAlchemyError as e:
                engine.dispose()
                logger.exception("Failed to connect to the database")
                raise DatabaseUnavailable("Could not connect to the database") from e

            self._engine = engine
            self._session_factory = sessionmaker(self._engine, expire_on_commit=False)

    def close_engine(self) -> None:
        with self._lock:
            if self._engine is not None:
                self._engine.dispose()
                self._engine = None
                self._session_factory = None

    def reset_pool_after_fork(self) -> None:
        """Call in a forked child if the parent had already called init_engine().
        dispose(close=False) discards the inherited connections WITHOUT closing them
        (closing would also break the parent's copies of the same sockets); the child
        then opens its own connections on demand."""
        with self._lock:
            if self._engine is not None:
                self._engine.dispose(close=False)

    def get_engine(self) -> Engine:
        if self._engine is None:
            raise DatabaseError("Engine is not initialised; call db.init_engine() first")
        return self._engine

    def _translate(self, e: sa_exc.SQLAlchemyError) -> DatabaseError:
        if isinstance(e, sa_exc.TimeoutError):
            return DatabaseUnavailable("Connection pool exhausted")
        if isinstance(e, sa_exc.DBAPIError):
            orig = e.orig
            if isinstance(orig, pg_errors.UniqueViolation):
                return DuplicateError("Record already exists")
            if isinstance(orig, pg_errors.ForeignKeyViolation):
                return ForeignKeyError("Referenced record does not exist")
            if isinstance(orig, (pg_errors.SerializationFailure, pg_errors.DeadlockDetected)):
                return TransientDatabaseError("Transaction conflict")
            if e.connection_invalidated or isinstance(orig, (psycopg.OperationalError, psycopg.InterfaceError)):
                return DatabaseUnavailable("Database connection problem")
        return DatabaseError("Database operation failed")

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        factory = self._session_factory
        if factory is None:
            raise DatabaseError("Engine is not initialised; call init_engine() first")

        try:
            with factory.begin() as session:
                yield session
        except sa_exc.SQLAlchemyError as e:
            translated = self._translate(e)
            sqlstate = getattr(getattr(e, "orig", None), "sqlstate", None)
            if isinstance(translated, (DuplicateError, ForeignKeyError)):
                logger.warning("Database constraint error (sqlstate=%s)", sqlstate)
            else:
                logger.exception("Database error (sqlstate=%s)", sqlstate)
            raise translated from e

db = PgDatabase()

db_retry = retry(
    retry=retry_if_exception_type(TransientDatabaseError),
    wait=wait_random_exponential(multiplier=0.1, max=2),
    stop=stop_after_attempt(5),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)
