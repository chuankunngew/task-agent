import logging
from lib.postgres.connection import NotFoundError, db, db_retry

from data_model.task.model import Task, TaskCreate, TaskOut, TaskUpdate, TaskPriority, TaskStatus, TaskCategory
from data_model.external_party.model import ExternalParty, normalize_party_name

from sqlalchemy import select, case
from sqlalchemy.orm import Session, joinedload

from util.constant import TASK_REQUEST_LIMIT, TASK_REQUEST_MAX

logger = logging.getLogger(__name__)

def _resolve_party(s: Session, name: str) -> ExternalParty:
    party = s.scalar(select(ExternalParty).where(ExternalParty.name == normalize_party_name(name)))
    if party is None:
        raise NotFoundError(f"External party not found: {name}")
    return party

def insert_task(data: TaskCreate) -> TaskOut | None:
    with db.session_scope() as s:
        try:
            task = Task(
                deadline=data.deadline_at(),
                description=data.description,
                status=data.status,
                priority=data.priority,
                category=data.category,
                external_party=_resolve_party(s, data.external_party_name)
            )
            s.add(task)
            s.flush()
            return TaskOut.model_validate(task)
        except Exception as e:
            s.rollback()
            logger.error(f"Failed to insert task: {e}")
            return None


_PRIORITY_RANK = case(
    (Task.priority == TaskPriority.HIGH, 0),
    (Task.priority == TaskPriority.MEDIUM, 1),
    else_=2
)

@db_retry
def get_tasks(
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    category: TaskCategory | None = None,
    limit: int = TASK_REQUEST_LIMIT,
) -> list[TaskOut]:
    conditions = []
    if status is not None:
        conditions.append(Task.status == status)
    else:
        conditions.append(Task.status != TaskStatus.COMPLETED)
    if priority is not None:
        conditions.append(Task.priority == priority)
    if category is not None:
        conditions.append(Task.category == category)

    stmt = (
        select(Task)
        .options(joinedload(Task.external_party))
        .where(*conditions)
        .order_by(Task.deadline, _PRIORITY_RANK, Task.id)
        .limit(min(limit, TASK_REQUEST_MAX))
    )

    logger.info(f"Executing query: {stmt}")
    with db.session_scope() as s:
        return [TaskOut.model_validate(t) for t in s.scalars(stmt)]

@db_retry
def update_task(task_id: int, patch: TaskUpdate) -> TaskOut:
    changes = patch.model_dump(exclude_none=True)
    if not changes:
        raise ValueError("No fields to update")

    with db.session_scope() as s:
        task = s.get(Task, task_id, options=[joinedload(Task.external_party)])
        if task is None:
            raise NotFoundError(f"Task not found: {task_id}")

        external_party_name = changes.pop("external_party_name", None)
        for field_name, value in changes.items():
            setattr(task, field_name, value)
        if external_party_name is not None:
            task.external_party = _resolve_party(s, external_party_name)
        s.flush()
        return TaskOut.model_validate(task)