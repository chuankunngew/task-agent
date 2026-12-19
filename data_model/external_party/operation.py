from sqlalchemy import select

from lib.postgres.connection import NotFoundError, db, db_retry
from data_model.external_party.model import (
    ExternalPartyCategory, ExternalPartyStatus, 
    ExternalParty, ExternalPartyCreate, ExternalPartyUpdate, ExternalPartyOut, normalize_party_name
)

def insert_external_party(data: ExternalPartyCreate):
    with db.session_scope() as s:
        party = ExternalParty(
            name=data.name,
            category=data.category,
            status=data.status,
            address=data.address,
            contact=data.contact,
            note=data.note
        )
        s.add(party)
        s.flush()
        return ExternalPartyOut.model_validate(party)

@db_retry
def get_external_party(name: str) -> ExternalPartyOut | None:
    stmt = select(ExternalParty).where(ExternalParty.name == normalize_party_name(name))

    with db.session_scope() as s:
        party = s.scalar(stmt)
        return ExternalPartyOut.model_validate(party) if party is not None else None

@db_retry
def search_external_parties(
    name_contains: str | None = None,
    category: ExternalPartyCategory | None = None,
    status: ExternalPartyStatus | None = None,
    limit: int = 30
) -> list[ExternalPartyOut]:
    conditions = []
    if name_contains:
        conditions.append(ExternalParty.name.contains(normalize_party_name(name_contains), autoescape=True))
    if category is not None:
        conditions.append(ExternalParty.category == category)
    if status is not None:
        conditions.append(ExternalParty.status == status)

    stmt = select(ExternalParty)
    if conditions:
        stmt = stmt.where(*conditions)

    stmt = stmt.order_by(ExternalParty.name, ExternalParty.id).limit(max(1, min(limit, 50)))

    with db.session_scope() as s:
        return [ExternalPartyOut.model_validate(p) for p in s.scalars(stmt)]

@db_retry
def update_external_party(name: str, patch: ExternalPartyUpdate) -> ExternalPartyOut:
    changes = {k: v for k, v in patch.model_dump.items() if v is not None}
    if not changes:
        raise ValueError("No fields to update")

    with db.session_scope() as s:
        party = s.scalar(select(ExternalParty).where(ExternalParty.name == normalize_party_name(name)))
        if party is None:
            raise NotFoundError(f"External party not found: {name}")

        for field_name, value in changes.items():
            setattr(party, field_name, value)

        s.flush()

        return ExternalPartyOut.model_validate(party)