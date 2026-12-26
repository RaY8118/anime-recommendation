# ✨ NekoRec: Anime Recommendation System

NekoRec is a full-stack anime recommendation web app. It lets users browse anime, view details, filter by genre, get content-based recommendations, manage a watchlist (with Auth0), and chat with a multi-model AI assistant.

## 🚀 Features

- 📚 **Browse Anime** — Explore a large collection of anime pulled from AniList.
- 🎬 **Anime Details** — View synopsis, genres, season/year, average score, and more.
- 🏷️ **Genre Exploration** — Discover and filter anime by genre.
- ❤️ **Content-Based Recommendations** — Get similar anime using vector embeddings of descriptions + metadata.
- 💡 **Suggest Anime** — Submit anime suggestions via the API.
- 💬 **AI Chatbot** — Multi-model RAG assistant built on LangGraph + OpenRouter, with SSE token streaming and Redis-backed session history.
- 👤 **Watchlist** — Auth0-protected watchlist with add/view/update/delete/status.
- 🧠 **Vector Search** — Embeddings generated from cleaned anime descriptions and stored in Qdrant for similarity scoring and metadata-filtered retrieval.

## 🛠️ Tech Stack

### Backend (FastAPI)

- **Python 3.12.3** — Core language (pinned in `pyproject.toml`).
- **FastAPI** — High-performance async web framework.
- **Uvicorn + Gunicorn** — ASGI server (production Docker image uses Gunicorn with Uvicorn workers).
- **uv** — Fast Python package/lockfile manager (`uv.lock`).
- **LangChain / LangGraph + LangChain-OpenRouter** — Multi-model chatbot as a RAG pipeline (intent/condition extraction → Qdrant retrieval → LLM response), with SSE streaming.
- **MongoDB (motor/pymongo)** — Stores anime metadata (`new_animes`) and the user watchlist.
- **Qdrant Cloud (langchain-qdrant, qdrant-client)** — Vector database for embeddings (`anime` collection) powering recommendations and chatbot retrieval.
- **Redis** — Stores chatbot conversation history with a TTL (`REDIS_HISTORY_TTL`).
- **Auth0 (authlib)** — JWT validation for protected routes (watchlist, ping-private).
- **OpenRouter** — Used for embeddings (`baai/bge-m3`) and LLM chat models.
- **AniList GraphQL API** — Source of truth for anime metadata.

### Data Ingestion (Go + gRPC)

- **Go 1.27.0** — Standalone fetcher binary at `backend/go-fetcher/` that walks AniList IDs and streams entries over **gRPC** to the Python ingest server (which does the Mongo upserts and Qdrant embedding flush — the Go side has no database dependency). See its README for details.

### Frontend (React + Vite)

- **React 19 + TypeScript** — UI framework.
- **Vite 7** — Build/dev server (HMR).
- **TanStack Query v5** — Data fetching, caching, and mutations.
- **Tailwind CSS v4** — Utility-first styling (`@tailwindcss/vite`).
- **React Router v7** — Client-side routing.
- **Auth0 React SDK** — Authentication (PKCE, refresh tokens).
- **Axios** — HTTP client for backend API.
- **Framer Motion, React Icons, Headless UI, Heroicons, React Markdown** — UI polish, accessible components, and markdown rendering.

## 🏗️ Architecture & Data Flow

1. **Ingest**: `backend/go-fetcher` walks AniList IDs and streams `IngestAnimeRequest`s over gRPC (`GRPC_INGEST_ADDR`, default `localhost:50051`) to the Python ingest server (`app/grpc_server/`), which validates each document against the `Anime` schema and bulk-replaces them into MongoDB collection `new_animes` (database `anime_recommendation`) at end-of-stream. Field presence travels through the protobuf contract (`app/proto/anime/v1/ingest.proto`, guarded by `buf breaking` + mapping tests on both sides).
2. **Embed**: Generate vector embeddings from cleaned descriptions (`app/services/embeddings/generate.py`, triggered by `GET /v1/animes/generate-embeddings`) and upsert them into the **Qdrant** collection `anime` (with payload indexes for genres, studios, status, season, score, popularity).
3. **Serve**: FastAPI (`app.main:app`) exposes REST API under `/v1/*` (animes, recommendations, chatbot, watchlist, ping). Recommendations use vector similarity via Qdrant (`app/services/anime_recommendations.py`); the chatbot is a LangGraph pipeline in `app/services/chatbot/` that extracts search constraints, queries Qdrant, and streams LLM responses over SSE.
4. **UI**: React app calls the backend via Axios (`src/services/api.ts`) and uses Auth0 for authenticated watchlist actions.

## 🚦 Quick Start

### Prerequisites

- **Python 3.12.3** (matches `pyproject.toml`; use a version manager like `pyenv` if needed)
- **Node.js LTS** or **Bun** (frontend lockfiles include both `package-lock.json` and `bun.lock`)
- **Go 1.27+** (to run the fetcher)
- **MongoDB** instance (Atlas or local)
- API keys: **OpenRouter API key**, **Auth0** tenant (domain, client ID, API audience)

### 1) Backend Setup

```bash
cd backend

# Install uv if not present
pip install uv

# Create venv and install deps (from uv.lock)
uv venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
uv sync --locked
```

Create `backend/.env` (gitignored). See [Environment Variables](#-environment-variables) below.

Run the API (dev):

```bash
uvicorn app.main:app --reload
# API at http://127.0.0.1:8000 (docs at /docs)
```

Production (Docker): image runs Gunicorn with Uvicorn workers on `${PORT:-8000}`.

### 2) Frontend Setup

```bash
cd frontend
npm install  # or bun install
npm run dev  # or bun dev
# App at http://localhost:5173
```

Build for production:

```bash
npm run build  # runs tsc -b && vite build
npm run preview
```

### 3) Data Ingestion (Go Fetcher + gRPC)

Start the two Python processes (three-process dev topology — the ingest path doesn't touch the REST API):

```bash
# terminal 1 — REST API (serves reads)
cd backend && uvicorn app.main:app --reload

# terminal 2 — gRPC ingest server (receives the fetcher's stream)
cd backend && PYTHONPATH=app/grpc_stub uv run python -m app.grpc_server.server

# terminal 3 — fetcher
cd backend/go-fetcher
go run ./cmd/fetcher
```

Then generate embeddings (with the backend running and Qdrant configured):

```bash
curl -X GET "http://127.0.0.1:8000/v1/animes/generate-embeddings?force=false"
# force=true re-embeds everything and overwrites existing Qdrant points
```

## 🔐 Environment Variables

### Backend (`backend/.env`)

| Variable | Required | Default | Notes |
| --- | --- | --- | --- |
| `MONGODB_URI` | Yes | — | MongoDB connection string |
| `AUTH0_DOMAIN` | Yes (auth-protected routes) | — | e.g. `your-tenant.auth0.com` |
| `AUTH0_API_AUDIENCE` | Yes | — | Auth0 API identifier/audience |
| `OPENROUTER_API_KEY` | Yes | — | Used for Gemini embeddings + LLM chat |
| `QDRANT_CLOUD_ENDPOINT` | Yes (recommendations/chatbot) | — | Qdrant Cloud cluster URL |
| `QDRANT_CLOUD_API_KEY` | Yes (recommendations/chatbot) | — | Qdrant Cloud API key |
| `REDIS_URL` | Yes (chatbot history) | — | Redis connection URL for chat session history |
| `REDIS_HISTORY_TTL` | No | `86400` | Chat history TTL in seconds |
| `ALLOWED_ORIGINS` | No | `*` | Comma-separated CORS origins |
| `ENV` | No | `DEVELOPMENT` | `DEVELOPMENT`/`PRODUCTION` affects CORS/logging behavior |

> Note: `GEMINI_API_KEY` may appear in local `.env`/CI but is not referenced by backend Python code; the app uses OpenRouter endpoints (e.g. `baai/bge-m3` for embeddings).

### Frontend (`frontend/.env`)

| Variable | Required | Notes |
| --- | --- | --- |
| `VITE_API_URL` | Yes | Backend base URL (e.g. `http://localhost:8000` or deployed URL) |
| `VITE_AUTH0_DOMAIN` | Yes | Auth0 domain |
| `VITE_AUTH0_CLIENT_ID` | Yes | Auth0 SPA client ID |
| `VITE_AUTH0_AUDIENCE` | Yes | Same audience as backend |

### Go Fetcher (env or `.env`)

The fetcher auto-loads `.env` from `./.env`, `../.env`, or `backend/.env`. The only backend-RPC knob is `GRPC_INGEST_ADDR` (default `localhost:50051`) plus `INGEST_TIMEOUT`; see `backend/go-fetcher/README.md` for the full configuration table (AniList batch/rate-limit settings, timeouts, retries). The Python gRPC server's port is `GRPC_PORT` (default `50051`, set in `backend/.env`).

## 📂 Project Structure

```text
.
├── README.md
├── GEMINI.md
├── .github/workflows/        # CI/CD: reusable test.yml gate, backend deploy to GCP Cloud Run, frontend to Cloudflare Pages
├── backend/
│   ├── Dockerfile            # Gunicorn+Uvicorn, uv-based build
│   ├── .dockerignore
│   ├── pyproject.toml        # Python deps + Python 3.12.3 pin
│   ├── uv.lock               # Locked deps
│   ├── fetch_anime.py        # Legacy helper (calls /animes/fetch without /v1)
│   ├── app/
│   │   ├── main.py           # FastAPI app, routers, CORS, request-timing middleware
│   │   ├── core/             # config, deps (MongoDB clients, DB name), qdrant, embeddings, auth0 security, sfw, text cleaning
│   │   ├── routers/          # animes.py, recommendations.py, chatbot.py, ping.py, watchlist.py
│   │   ├── schemas/          # Pydantic models (animes, recommendations, chatbot, watchlist, common)
│   │   ├── services/         # anime_recommendations.py (Qdrant similarity), embeddings/generate.py (Qdrant upsert), chatbot/ (LangGraph RAG pipeline)
│   │   ├── grpc_server/      # gRPC ingest side: server, servicer, service (Mongo upsert + embed flush), mapping
│   │   ├── grpc_stub/        # Generated Python protobuf stubs (committed)
│   │   └── proto/            # anime/v1/ingest.proto — the Go↔Python contract
│   ├── tests/                # Python smoke tests (pytest; no live services needed)
│   └── go-fetcher/           # Go AniList → gRPC-streaming fetcher (cmd/, internal/, gen/, go.mod)
└── frontend/
    ├── index.html
    ├── vite.config.ts         # React + @tailwindcss/vite, manual vendor chunks
    ├── tailwind.config.js     # Dark mode (class), custom animations
    ├── eslint.config.js       # Flat ESLint (TS + React hooks)
    ├── tsconfig*.json
    ├── package.json           # Scripts: dev/build/lint/preview (no tests)
    └── src/
        ├── main.tsx           # QueryClient + Auth0Provider
        ├── App.tsx            # Routes, health ping, global Chatbot
        ├── components/        # Navbar, AnimeCard/Skeleton, Chatbot, ChatAnimeCard, ThemeToggle, Loader, etc.
        ├── pages/             # Home, Browse, AnimeDetails, Recommendations, Genres, Suggest, Watchlist
        ├── hooks/             # useMediaQuery, newDebounce
        ├── services/api.ts    # Centralized axios calls to /v1/* (chat streaming via fetch + SSE)
        └── types/             # anime.ts, watchlist.ts
```

## 🚀 Deployment

- **Backend**: Built as Docker image (`ray8118/anime-recommendations:latest` and `${GITHUB_SHA::7}`) and pushed to Docker Hub via GitHub Actions (`deploy-backend-gcp.yml`), then deployed to **GCP Cloud Run** (`docker.io/ray8118/anime-recommendations:${GITHUB_SHA::7}`).
- **Frontend**: Built with Bun (`bun run build`) in CI (`deploy-frontend.yml`) and deployed to **Cloudflare Pages** (`project-name: nekorec`), outputting `frontend/dist/`.
- **Test gate**: Both deploy workflows call the reusable `.github/workflows/test.yml` and their deploy jobs have `needs: test`, so a failed check stops the deploy before the Docker push/deploy (`backend`) or Cloudflare publish (`frontend`). Pull requests run the tests only; deploys happen on `master` only. Keep Cloudflare git-push auto-deploy **disabled** so the Actions workflow is the only deploy path.

## 🧪 Tests

All checks run in CI via `.github/workflows/test.yml` on every push/PR touching `backend/**` or `frontend/**`. The same commands can be run locally:

- **Go** (`backend/go-fetcher/`): `go test ./... && go vet ./...` — ingest loop (range walking, batch clamping, skip-and-continue on failure, cancellation, pacing), config loading, AniList client (retries/GraphQL errors), the domain→proto presence contract (`internal/ingest/mapping_test.go`), and media transform/cleaning.
- **Python** (`backend/`): `uv sync --locked --group test && uv run --no-sync pytest -q` — smoke tests in `backend/tests/` cover `/health` and `/v1/models`, import-time breakage, and the gRPC→Mongo document mapping (unset proto fields → `None`, present fields validated through the `Anime` schema). The pytest deps live in a `test` dependency group, so the production Docker build (`uv sync --locked`) does not install them. `conftest.py` stubs Qdrant/OpenRouter embeddings before imports, so no `.env` or live services are needed.
- **Frontend** (`frontend/`): `bun install --frozen-lockfile && bun run lint && bun run build` — ESLint plus `tsc -b && vite build` act as the typecheck gate; no component test suite yet.
- **Proto**: `buf breaking --against ".git#commit=$(git rev-parse HEAD~1),subdir=backend/app/proto"` runs in CI to catch wire-incompatible changes to `app/proto/anime/v1/ingest.proto` (requires `fetch-depth: 0`). `buf lint` is available but not a gate: the current RPC/message names already violate its recommended rules, and renaming them would be breaking.

## 🤝 Contributing

Contributions welcome! Feel free to open issues or submit pull requests.