from enum import Enum
from datetime import date, time, datetime, timedelta, timezone

from sqlalchemy import BigInteger, Text, DateTime, Index, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from data_model.common.base import Base, _enum_col
from data_model.external_party.model import ExternalParty, ExternalPartyOut
from util.constant import BUSINESS_TZ, TASK_DEFAULT_DEADLINE_DAYS, TASK_REQUEST_LIMIT, TASK_REQUEST_MAX

from pydantic import BaseModel, ConfigDict, Field, field_validator

class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in progress"
    COMPLETED = "completed"

class TaskPriority(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

class TaskCategory(Enum):
    TRADE_IN = "trade-in"
    DELIVERY = "delivery"
    ORDER = "order"



class Task(Base):
    __tablename__ = "task"
    __table_args__ = (Index("ix_task_status_deadline", "status", "deadline"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[TaskStatus] = mapped_column(_enum_col(TaskStatus, "task_status")) # refer to the enum under create_task.sql
    priority: Mapped[TaskPriority] = mapped_column(_enum_col(TaskPriority, "task_priority"))
    category: Mapped[TaskCategory] = mapped_column(_enum_col(TaskCategory, "task_category"))
    external_party_id: Mapped[int] = mapped_column(
        ForeignKey("task.external_party.id"), index=True
    )

    external_party: Mapped[ExternalParty] = relationship()

class TaskFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    category: TaskCategory | None = None
    limit: int = Field(default=TASK_REQUEST_LIMIT, ge=1, le=TASK_REQUEST_MAX)

class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    deadline: datetime
    description: str
    status: TaskStatus
    priority: TaskPriority
    category: TaskCategory
    external_party_id: int | None
    external_party: ExternalPartyOut | None

class TaskCreate(BaseModel):
    deadline: date | None = Field(
        default=None,
        description=(
            "Due date as YYYY-MM-DD. Work it out from user's wording using today's date from the"
            "system prompt (e.g. 'Friday' = the next upcoming Friday)."
            f" Omit if the user gives no deadline; it then defaults to {TASK_DEFAULT_DEADLINE_DAYS} days from now."
        )
    )
    description: str = Field(
        min_length=1, max_length=2000, 
        description="What needs to be done, in one or two sentences. Use user wordings if provided."
    )
    status: TaskStatus = Field(
        default=TaskStatus.PENDING, 
        description=f"Use pending unless user signals it is already ongoing ({TaskStatus.IN_PROGRESS})"
    )
    priority: TaskPriority = Field(
        default=TaskPriority.MEDIUM,
        description="Use medium unless user signals urgency (high) or implies it can wait (low)."
    )
    category: TaskCategory = Field(
        description="which kind of task this is. If unclear, ask user instead of guessing."
    )
    external_party_name: str = Field(
        min_length=1, max_length=100, 
        description=(
            "Exact name of the external party(supplier or client) responsible for the task."
            "It must already exist. If the user did not name one, ask them instead of guessing."
        )
    )

    @field_validator("deadline")
    @classmethod
    def _not_in_past(cls, v: date | None) -> date | None:
        today = datetime.now(BUSINESS_TZ).date()
        if v is not None and v < today:
            raise ValueError(f"deadline {v} is in the past; today is {today}")
        return v

    def deadline_at(self) -> datetime:
        if self.deadline is None:
            return datetime.now(timezone.utc) + timedelta(days=TASK_DEFAULT_DEADLINE_DAYS)
        return datetime.combine(self.deadline, time(23,59,59), tzinfo=BUSINESS_TZ)

class TaskUpdate(BaseModel):
    deadline: datetime | None = None
    description: str | None = Field(default=None, min_length=1, max_length=2000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    category: TaskCategory | None = None
    external_party_name: str | None = None

class UpdateTaskInput(TaskUpdate):
    model_config = ConfigDict(extra="forbid")

    task_id: int = Field(ge=1, description="Id of the task to change. Get it from user, don't guess.")