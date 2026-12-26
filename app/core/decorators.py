import functools
import logging

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.exceptions import (
    AppException,
    DatabaseIntegrityError,
    DatabaseOperationError,
    InternalServerError,
)

logger = logging.getLogger(__name__)


def transactional(func):
    """
    Decorator that wraps an async service method in a database transaction.

    Automatically commits `self.db` on success and rolls back on any failure:
    - Re-raises domain exceptions (`AppException`) after rollback and warning log.
    - Converts `IntegrityError` into `DatabaseIntegrityError` (409 Conflict).
    - Converts `SQLAlchemyError` into `DatabaseOperationError` (500).
    - Converts unexpected exceptions into `InternalServerError` (500).

    Requires the decorated method's class instance (`self`) to expose an
    active SQLAlchemy `AsyncSession` via `self.db`.
    """

    @functools.wraps(func)
    async def wrapper(self, *args, **kwargs):
        try:
            result = await func(self, *args, **kwargs)
            await self.db.commit()
            return result

        except AppException as exc:
            await self.db.rollback()
            logger.warning(
                "[%s] in %s.%s: %s",
                exc.__class__.__name__,
                self.__class__.__name__,
                func.__name__,
                exc,
            )
            raise

        except IntegrityError as exc:
            await self.db.rollback()
            logger.warning(
                "IntegrityError in %s.%s: %s",
                self.__class__.__name__,
                func.__name__,
                exc,
            )
            raise DatabaseIntegrityError() from exc

        except SQLAlchemyError as exc:
            await self.db.rollback()
            logger.exception(
                "SQLAlchemyError in %s.%s", self.__class__.__name__, func.__name__
            )
            raise DatabaseOperationError() from exc

        except Exception as exc:
            await self.db.rollback()
            logger.exception(
                "Unexpected error in %s.%s", self.__class__.__name__, func.__name__
            )
            raise InternalServerError() from exc

    return wrapper
