# Local setup guide

This guide gets a contributor from a clean checkout to a working local demo.

## 1. Prepare Python

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The test suite imports the backend as a package, so use `PYTHONPATH=backend`
when running commands from the repository root.

## 2. Configure the application

```bash
cp .env.example .env
```

Leave provider credentials blank for the deterministic local demo. The API
will create its local database on first startup. Do not place `aios.db` in the
repository or in a cloud-synced directory.

## 3. Start the API

```bash
export PYTHONPATH="$PWD/backend"
uvicorn app.main:app --reload --app-dir backend
```

Check <http://localhost:8000/health>. The response deliberately reports only
that the database is local; it does not disclose an absolute filesystem path.

## 4. Start a UI

For the primary Vite UI:

```bash
cd frontend
cp .env.example .env
npm ci
npm run dev
```

For the optional monitoring dashboard:

```bash
cd dashboard
cp .env.example .env.local
npm ci
npm run dev
```

## 5. Enable optional integrations

Add only the credentials required by the feature under test:

- `DEEPSEEK_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`, or
  `XAI_API_KEY` for model-backed features. Grok stays unused until a caller
  selects a `grok` model id. `MODEL_GROK` defaults to `grok-4.7`.
- `VITE_CLERK_PUBLISHABLE_KEY` and matching backend Clerk settings for Clerk
  authentication
- `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` for the human action-gate bot

The public checkout does not include operational daemon files or a personal
cloud deployment script. Use the Docker example for a reproducible local
container run:

```bash
cp .env.example .env
docker compose -f deploy/docker-compose.yml up --build
```

The compose example is local-only and serves the optional proxy at
<http://localhost:8080>. Configure a real hostname, certificates, and an
external access boundary separately before exposing the service.

## 6. Run verification

```bash
PYTHONPATH=backend python -m pytest backend/tests -q
(cd frontend && npm ci && npm run build)
(cd dashboard && npm ci && npm run build)
```

If a build or test needs a provider, use a temporary local environment value;
never write the credential into source, a fixture, a screenshot, or a log.
