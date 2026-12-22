# Task Agent

An LLM agent that lets small teams create, update and query tasks.
Event-driven pipeline: webhook → queue → worker → agent.

> Status: v0.1, in active development.

## Architecture
```mermaid
flowchart LR
    T[Telegram] --> W[FastAPI webhook]
    W --> Q[(Queue: Redis or SQS)]
    Q --> K[Worker]
    K --> A[Agent loop]
    A --> R[Tool registry]
    A --> S[Skill registry]
    A --> L[LLM API]
```

## Project layout
| Path | Purpose |
|---|---|
| `server/` | FastAPI webhook, queue abstraction, worker |
| `lib/` | Agent runtime, database access |
| `skill/` | Skill definitions (e.g. task creation flow) |
| `data_model/` | Models |
| `eval/` | Eval cases and runner |
| `util/` | Shared helpers |
| `main.py` | Entry point |  <!-- confirm -->
| `demo.py` | Local demo for database access |  <!-- confirm -->

## Design notes
- **Queue abstraction:** one interface, Redis locally, SQS in cloud.
- **Agent turn:** model call → tool call → result → repeat.
- **Registries:** add a tool or a skill.

## Roadmap
Context manager, hybrid retrieval