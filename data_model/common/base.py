from enum import Enum

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.dialects.postgresql import ENUM as PGEnum

class Base(DeclarativeBase):
    metadata = MetaData(schema="task")

def _enum_col(enum_cls: type[Enum], pg_type_name: str) -> PGEnum:
    return PGEnum(
        enum_cls,
        name=pg_type_name,          # e.g. "task_status"
        schema="task",
        values_callable=lambda e: [m.value for m in e],
        create_type=False,
        validate_strings=True
    )