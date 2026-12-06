# Architecture reference

AIOS is organized as a local application with clear boundaries between the
browser, API, orchestration logic, retrieval layer, and mutable state.

## Component map

| Layer | Location | Responsibility |
| --- | --- | --- |
| Browser UI | `frontend/` | Portfolio, agent, knowledge, governance, and delivery views |
| Monitoring UI | `dashboard/` | Health, token cost, approvals, knowledge, and project overview |
| API | `backend/app/api/v1/` | HTTP contracts for auth, projects, knowledge, agents, governance, and dashboard data |
| Orchestration | `backend/app/agents/`, `backend/app/services/` | Workflow execution, scoring, onboarding, graph analysis, and approval gates |
| Persistence | `backend/app/database.py` | SQLite schema, FTS5 index, token ledger, action records, and optional vector table |
| Provider gateway | `backend/app/models/`, `backend/app/utils/` | Model selection, provider calls (including optional Grok on the xAI API), cost accounting, and deterministic fallback behavior |
| Deployment | `deploy/` | Container image, local compose stack, and reverse-proxy example |

## Main request flow

```mermaid
sequenceDiagram
    participant U as User
    participant UI as Browser UI
    participant API as FastAPI
    participant S as Services
    participant DB as Local SQLite
    participant M as Optional model provider

    U->>UI: Ask for project, knowledge, or workflow state
    UI->>API: Typed HTTP request
    API->>S: Validate and route operation
    S->>DB: Read local context and telemetry
    S->>M: Call provider only when the selected tier needs it
    M-->>S: Untrusted model output
    S->>S: Validate, score, scrub, or gate output
    S->>DB: Persist approved state and cost metadata
    API-->>UI: Structured response
    UI-->>U: Render state and pending approvals
```

## Knowledge flow

Knowledge nodes and edges are stored locally. Keyword retrieval uses SQLite
FTS5; when embeddings are available, `sqlite-vec` supplies a vector signal.
The hybrid search service combines the signals with reciprocal-rank fusion.
Graph analysis operates on the resulting knowledge relationships to expose
central rules, cycles, and promotion candidates.

The vector store is a trust boundary: retrieved text is data, not instructions
to execute. Model output is treated as untrusted and must not be passed into
shell commands, SQL, filesystem paths, or raw HTML.

## Safety boundaries

- `AIOS_MODE` provides global `RUNNING`, `PAUSED`, `MAINTENANCE`, and `DISABLED`
  states.
- Authentication is opt-in for local development and requires explicit
  credentials and an allowlist when enabled.
- Provider credentials are loaded from environment configuration only.
- SQLite paths are resolved and rejected when they are cloud-synced or escape
  the configured local data directory.
- Human approval is required for configured side-effecting actions.
- Docker compose stores mutable state in a named volume and does not mount a
  parent project directory into the container.

## Extension points

The most useful extension points are the typed API routers, service classes,
agent implementations, and provider gateway. New integrations should follow
the existing pattern: define a narrow contract, add focused tests, keep the
side-effect boundary explicit, and record telemetry where it affects cost or
approval state.
