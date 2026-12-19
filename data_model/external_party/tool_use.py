import json

from data_model.external_party.model import (
    ExternalPartyCategory, ExternalPartyStatus, ExternalPartyFilter, ExternalPartyGetInput,
    ExternalPartyCreate, ExternalPartyUpdate, ExternalPartyUpdateInput
)
from data_model.external_party.operation import insert_external_party, search_external_parties, get_external_party, update_external_party
from util.constant import EXTERNAL_PARTY_REQUEST_LIMIT, EXTERNAL_PARTY_REQUEST_MAX

from pydantic import ValidationError

create_external_party_tool = {
    "name": "create_external_party",
    "description": (
        "Create a new external party from user's message. "
        "If name or address is missing, ask user instead of guessing."
    ),
    "input_schema": ExternalPartyCreate.model_json_schema(),
}

def run_create_external_party(tool_input: dict) -> tuple[str, bool]:
    try:
        data = ExternalPartyCreate.model_validate(tool_input)
        external_party = insert_external_party(data)
    except ValidationError as e:
        problem = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return (
            f"Invalid input: {problem}. If a value is missing or unclear, ask the user instead of guessing."
        ), True
    return external_party.model_dump_json(), False

search_external_parties_tool = {
    "name": "search_external_parties",
    "description": (
        "List external parties that contain name or keywords provided by user, optionally filtered by category or status. "
        "Use it when user or other tools need to check if a particular external party or external parties with certain keywords exist. "
        "By default parties with INACTIVE or ENDED are not included; pass status=inactive or status=ended to see them. "
        "Returns a JSON list with id, name, category, status, address and contact. "
        "If the list is empty, tell the user there are no matching external parties."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {
                "type": "string", 
                "description": "The name or keyword of external parties requested. This cannot be empty.",
            },
            "category": {
                "type": "string", "enum": [pc.value for pc in ExternalPartyCategory],
                "description": "The category of external parties requested. This is optional."
            },
            "status": {
                "type": "string", "enum": [ps.value for ps in ExternalPartyStatus],
                "description": "The status of external parties requested. This is optional."
            },
            "limit": {
                "type": "integer", "minimum": 1, "maximum": EXTERNAL_PARTY_REQUEST_MAX,
                "description": f"The maximum number of external parties to request. If not provided, default to {EXTERNAL_PARTY_REQUEST_LIMIT}."
            }
        }
    }
}

assert set(search_external_parties_tool["input_schema"]["properties"]) == set(ExternalPartyFilter.model_fields), "schema and ExternalPartyFilter differ"

def run_search_external_party(tool_input: dict) -> tuple[str, bool]:
    try:
        data = ExternalPartyFilter.model_validate(tool_input)
    except ValidationError as e:
        problem = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return (
            f"Invalid input: {problem}. If a value is missing or unclear, ask the user instead of guessing."
        ), True

    external_parties = search_external_parties(data.name, data.category, data.status, data.limit)
    rows = []
    for party in external_parties:
        row = party.model_dump_json()
        rows.append(row)
    return json.dumps(rows, indent=2, ensure_ascii=False), False

get_external_party_tool = {
    "name": "get_external_party",
    "description": (
        "Get details of an external party. "
        "When an external party name is provided, check if the party exists with search_external_parties. "
        "If none is returned, tell user there are no matching parties. "
        "If there are more than one external parties returned from search_external_parties, send the list of external parties to user and tell the user to pick one. "
        "Return a JSON formatted details of the external party."
    ),
    "input_schema": ExternalPartyGetInput.model_json_schema()
}

def run_get_external_party(tool_input: dict) -> tuple[str, bool]:
    try:
        data = ExternalPartyGetInput.model_validate(tool_input)
    except ValidationError as e:
        problem = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return (
            f"Invalid input: {problem}. If a value is missing or unclear, ask the user instead of guessing."
        ), True

    external_party = get_external_party(data.name)
    if not external_party:
        return f"No external party found with name: {data.name}", True
    
    row = external_party.model_dump_json()
    return json.dumps(row, indent=2, ensure_ascii=False), False

update_external_party_tool = {
    "name": "update_external_party",
    "description": (
        "Change fields of an existing external party. Provide external party name. "
        "When an external party name is provided, check if the party exists with search_external_parties. "
        "If none is returned, tell user there are no matching parties. "
        "If there are more than one external parties returned from search_external_parties, send the list of external parties to user and tell the user to pick one. "
        "Return the updated external party."
    ),
    "input_schema": ExternalPartyUpdateInput.model_json_schema()
}

def run_update_external_party(tool_input: dict) -> tuple[str, bool]:
    try:
        inp = ExternalPartyUpdateInput.model_validate(tool_input)
        patch = ExternalPartyUpdate.model_validate(inp.model_dump(exclude={"name"}))
        external_party = update_external_party(inp.name, patch)
    except ValidationError as e:
        problem = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
        return (
            f"Invalid input: {problem}. If a value is missing or unclear, ask the user instead of guessing."
        ), True
    except ValueError as e:
        return f"{e}. Pass at least one field to change.", True

    row = external_party.model_dump_json()
    return json.dumps(row, indent=2, ensure_ascii=False), False
