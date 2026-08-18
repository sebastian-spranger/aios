# AIOS dashboard

This directory contains the optional Next.js executive dashboard. It reads
aggregated health, token, knowledge, approval, and project data from the
FastAPI service.

Run the backend first, then:

```bash
cp .env.example .env.local
npm ci
npm run dev
```

Open <http://localhost:3000>. The primary Vite interface in `frontend/` is the
default UI shipped by the Docker image; this dashboard is useful when you want
the denser monitoring view during development.
