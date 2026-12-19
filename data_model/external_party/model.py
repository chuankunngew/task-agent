from enum import Enum
from datetime import datetime
from typing import Any

from data_model.common.base import Base, _enum_col
from util.constant import EXTERNAL_PARTY_REQUEST_LIMIT, EXTERNAL_PARTY_REQUEST_MAX
from sqlalchemy import BigInteger, Text, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB

from pydantic import BaseModel, ConfigDict, Field, field_validator

class ExternalPartyCategory(Enum):
    SUPPLIER = "supplier"
    CLIENT = "client"

class ExternalPartyStatus(Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ENDED = "ended"

def normalize_party_name(name: str) -> str:
    return name.strip().upper()

class ExternalParty(Base):
    __tablename__ = "external_party"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    name: Mapped[str] = mapped_column(Text)
    address: Mapped[str] = mapped_column(Text)
    contact: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    category: Mapped[ExternalPartyCategory] = mapped_column(_enum_col(ExternalPartyCategory, "external_party_category"))
    status: Mapped[ExternalPartyStatus] = mapped_column(_enum_col(ExternalPartyStatus, "external_party_status"))
    note: Mapped[str] = mapped_column(Text)

class ExternalPartyFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    category: ExternalPartyCategory | None = None
    status: ExternalPartyStatus | None = None
    limit: int = Field(default=EXTERNAL_PARTY_REQUEST_LIMIT, ge=1, le=EXTERNAL_PARTY_REQUEST_MAX)

class ExternalPartyGetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1, max_length=200,
        description="The name of the external party to update. Must be unique and not blank."
    )

    @field_validator("name")
    @classmethod
    def _normalize_name(cls, v: str) -> str:
        v = normalize_party_name(v)
        if not v:
            raise ValueError("name must not be blank")
        return v

class ExternalPartyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    name: str
    address: str
    contact: dict[str, Any]
    category: ExternalPartyCategory
    status: ExternalPartyStatus
    note: str

class ExternalPartyCreate(BaseModel):
    name: str = Field(
        min_length=1, max_length=200,
        description="The name of the external party. Must be unique and not blank."
    )
    address: str = Field(
        min_length=1, max_length=500,
        description="The address of the external party. Must not be blank."
    )
    contact: dict[str, Any] = Field(
        default_factory=dict,
        description="A JSON object containing contact information for the external party. This is optional."
    )
    category: ExternalPartyCategory = Field(
        default=ExternalPartyCategory.SUPPLIER,
        description="The category of the external party. Must be one of 'supplier' or 'client'."
    )
    status: ExternalPartyStatus = Field(
        default=ExternalPartyStatus.ACTIVE,
        description="The status of the external party. Must be one of 'active', 'inactive', or 'ended'."
    )
    note: str = Field(
        default="", max_length=1000,
        description="A note about the external party. This is optional."
    )

    @field_validator("name")
    @classmethod
    def _normalize_name(cls, v: str) -> str:
        v = normalize_party_name(v)
        if not v:
            raise ValueError("name must not be blank")
        return v

class ExternalPartyUpdate(BaseModel):
    address: str | None = None
    contact: dict[str, Any] | None = None
    category: ExternalPartyCategory | None = None
    status: ExternalPartyStatus | None = None
    note: str | None = None

class ExternalPartyUpdateInput(ExternalPartyUpdate):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1, max_length=200,
        description="The name of the external party to update. Must be unique and not blank."
    )

    @field_validator("name")
    @classmethod
    def _normalize_name(cls, v: str) -> str:
        v = normalize_party_name(v)
        if not v:
            raise ValueError("name must not be blank")
        return v