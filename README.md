# AIOS — a personal AI operating system

AIOS is a local-first orchestration platform for projects, knowledge, model
workflows, and human approval gates. It combines a FastAPI backend with a
React interface and an optional Next.js executive dashboard.

The interesting part is not “chat with an LLM.” It is the system around the
model: structured project context, hybrid retrieval, token/cost telemetry,
pause controls, graph-backed knowledge, and explicit approval before
side-effecting actions.

> Public-release note: this repository is the sanitized portfolio edition. It
> contains application code, generic tests, and public setup documentation. It
> intentionally does not contain personal project data, private notes, local
> databases, credentials, machine launchers, or internal operating logs.

## What this demonstrates

- FastAPI service boundaries with typed settings and API schemas
- React/Vite UI for project portfolio, agents, delivery, knowledge, and governance
- Optional Next.js monitoring dashboard for health, costs, approvals, and projects
- Local SQLite persistence with FTS5 and optional `sqlite-vec` embeddings
- Hybrid retrieval using keyword and vector signals
- Multi-tier model routing with token/cost ledger instrumentation
- Optional Grok (xAI) chat completions, selected by model id; local mode stays the default
- Human action gates and global pause/maintenance modes
- Graph analysis for knowledge relationships and rule promotion
- Docker-based local deployment without mounting an external workspace

## Architecture

```mermaid
flowchart LR
    browser["Browser"] --> vite["React + Vite UI"]
    browser --> next["Optional Next.js dashboard"]
    vite --> api["FastAPI API"]
    next --> api
    api --> settings["Typed settings + safety gates"]
    api --> orchestration["Agents + workflow engine"]
    api --> retrieval["Hybrid retrieval"]
    api --> ledger["Token and action ledger"]
    retrieval --> sqlite["Local SQLite\nFTS5 + sqlite-vec"]
    orchestration --> gateway["Provider gateway\noptional model APIs"]
    orchestration --> approvals["Human approval gate"]
    graph["Graph analysis"] --> retrieval
```

See [docs/architecture.md](docs/architecture.md) for the component map,
trust boundaries, and the main data flows.

## Quick start

Requirements: Python 3.11+, Node.js 20+, npm, and a local SQLite installation.
The application can boot without model credentials; provider keys are only
needed for the corresponding AI features.

```bash
git clone <your-github-url>
cd aios

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

cp .env.example .env
export PYTHONPATH="$PWD/backend"

# Terminal 1: API backend
uvicorn app.main:app --reload --app-dir backend

# Terminal 2: Vite development UI
cd frontend
cp .env.example .env
npm ci
npm run dev
```

Open <http://localhost:5173>. With `ENABLE_AUTH=false` (the default in the
template), the local UI passes through directly. To let the backend serve the
Vite UI instead, first run `npm run build` in `frontend`; the backend serves
that built output when `frontend/dist/` exists. To enable the local access code
flow, set `ENABLE_AUTH=true`, provide a long random `AUTH_SECRET_KEY`, a
separate `FOUNDER_INVITE_CODE`, and at least one `ALLOWED_FOUNDER_EMAILS`
value.

For the optional Next.js dashboard:

```bash
cd dashboard
cp .env.example .env.local
npm ci
npm run dev
```

Open <http://localhost:3000> after the API is running.

## Verification

Run the backend tests with the package’s import path configured:

```bash
PYTHONPATH=backend python -m pytest backend/tests -q
```

Build both frontends before opening a pull request:

```bash
(cd frontend && npm ci && npm run build)
(cd dashboard && npm ci && npm run build)
```

## Configuration and data locality

Copy `.env.example` to `.env`; never commit either real credentials or a local
database. Mutable state defaults to an OS-local application-data directory and
is rejected when it resolves inside common cloud-synced folders. The Docker
compose example stores database state in a named volume and exposes the API
only on `127.0.0.1` by default.

To run the local container example:

```bash
docker compose -f deploy/docker-compose.yml up --build
```

The optional reverse proxy is available at `http://127.0.0.1:8080`. This
example does not configure a public hostname or TLS.

The default setup does not call any model provider. Add only the provider key
needed for the feature you are testing. Clerk is optional and must be supplied
through `VITE_CLERK_PUBLISHABLE_KEY`; there is no publishable key in source.

## Using Grok

Grok is optional. With no `XAI_API_KEY`, AIOS does not call xAI and keeps the
local deterministic fallback, or whichever other provider you already configured.

```bash
export XAI_API_KEY="your-key"
# optional overrides
export XAI_BASE_URL="https://api.x.ai/v1"
export MODEL_GROK="grok-4.7"
```

`MODEL_GROK` defaults to `grok-4.7`. Select it by passing `grok`, `grok-4.7`,
or `xai/grok-4.7` as the model id. The bare alias `grok` uses `MODEL_GROK`.
Other defaults stay on their existing providers.

```python
from app.models.gateway import AsyncModelGateway

gateway = AsyncModelGateway()
response = await gateway.complete(
    "Summarize the risks in this design.",
    system_prompt="Be concise.",
    model="grok",
)
print(response.content)
```

The call is `POST https://api.x.ai/v1/chat/completions` with a bearer token.
Standard-context prices are recorded on the token ledger; a prompt of 200k
tokens or more uses xAI's long-context rates. Keep the API key in the
environment or a local `.env` file, and do not commit it.

## Screenshots and demo

The public repository is intentionally source-first. Add screenshots or a
short screen recording under `docs/media/` after running the local demo, and
reference them here once captured. Do not use screenshots containing personal
project names, email addresses, filesystem paths, tokens, or private dashboard
data.

## Public/private boundary

The following internal materials stay out of the public release:

- `.env*` files, provider credentials, auth secrets, and local databases
- private project-management notes, evolution history, and agent instructions
- generated caches, build output, nested Git metadata, and local logs
- machine-specific launch agents and deployment scripts
- personal portfolio/project names and operational endpoints

The `.gitignore` encodes this boundary for a fresh public repository. Private
files may still exist in a developer's working copy; the important boundary is
the exact set of files staged for publication. Before your first push, inspect
`git status --ignored` and run a secret scan against the exact files you plan
to stage.

## Current prototype boundaries

AIOS is a serious working prototype, not a hosted multi-tenant product. The
public version keeps the local-first architecture visible while leaving some
production work explicit: stronger session cookies, endpoint rate limiting,
observability, migrations, and a full deployment guide for a chosen host.

## License

This project is released under the [MIT License](LICENSE).
