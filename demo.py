from datetime import datetime, timedelta, timezone

from lib.postgres.connection import db

from data_model.external_party.model import ExternalPartyCategory, ExternalPartyStatus, ExternalPartyCreate
from data_model.external_party.operation import insert_external_party
from data_model.task.model import TaskPriority, TaskCategory, TaskStatus, TaskCreate, TaskUpdate
from data_model.task.operation import insert_task, get_tasks, update_task

def main() -> None:
    db.init_engine()

    insert_external_party(ExternalPartyCreate(
        name="supplier 1", address="address1", 
        category=ExternalPartyCategory.SUPPLIER, status=ExternalPartyStatus.ACTIVE
    ))
    insert_external_party(ExternalPartyCreate(
        name="supplier 2", address="address2", 
        category=ExternalPartyCategory.SUPPLIER, status=ExternalPartyStatus.ACTIVE
    ))

    deadline = datetime.now(timezone.utc) + timedelta(days=3)
    task_1 = insert_task(TaskCreate(
        deadline=deadline, description="deliver crate", 
        priority=TaskPriority.HIGH, category=TaskCategory.DELIVERY, external_party_name="supplier 1"
    ))
    insert_task(TaskCreate(
        deadline=deadline, description="process order", 
        priority=TaskPriority.LOW, category=TaskCategory.ORDER
    ))
    insert_task(TaskCreate(
        deadline=deadline, description="appraise phone", 
        status=TaskStatus.IN_PROGRESS, category=TaskCategory.TRADE_IN, external_party_name="supplier 2"
    ))

    print("\ninserted:", task_1.model_dump(mode="json", include={"id", "status", "priority", "external_party"}))

    show = lambda ts: [(t.priority.value, t.status.value, t.description) for t in ts]
    print("open tasks (high -> low):", show(get_tasks()))

    updated = update_task(task_1.id, TaskUpdate(status=TaskStatus.COMPLETED))
    print("updated only status:", updated.status.value, "| description untouched:", updated.description)
    print("open tasks now:", show(get_tasks()))
    print("completed tasks:", show(get_tasks(status=TaskStatus.COMPLETED)))

    db.close_engine()

if __name__ == "__main__":
    main()