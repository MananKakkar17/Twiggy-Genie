# Twiggy Genie

Order food from any AI assistant over MCP. This repo has three pieces:

1. **Twiggy Commerce API**: restaurants, menus, carts, orders and an order-status simulator.
2. **Twiggy MCP server**: the same commerce features as MCP tools (Streamable HTTP, bearer token per user).
3. **Genie**: Twiggy's own web chat agent, which uses the same MCP tools.

> Status: in progress. Done so far: project scaffold, database, dataset seeding, auth and profile.

## Layout

    backend/    Python (FastAPI) API, MCP server and agent
    frontend/   React web app
    data/       Restaurant, dish and sample-intent dataset
    evals/      End-to-end eval script

## Run the backend locally

You need Python 3.12 or newer, [uv](https://docs.astral.sh/uv/) and a Postgres database.

    cd backend
    uv sync
    cp ../.env.example ../.env
    uv run python -m app.seed
    uv run uvicorn app.main:app --reload

Edit `.env` before the last two commands. `DATABASE_URL` is a Postgres connection string. For a
local Postgres, create an empty database named `twiggy` and use your own port and password.
For a hosted database such as Neon, paste the connection string it gives you.

`python -m app.seed` creates the tables and loads 120 restaurants and 3,000 dishes. It is safe to
run again.

Open <http://localhost:8000/docs> for interactive API docs and <http://localhost:8000/health> for status.

## Getting a test token

    curl -X POST http://localhost:8000/api/eval/token \
      -H "Content-Type: application/json" \
      -d '{"diet": "jain", "allergens": ["gluten"], "city": "Pune", "budget": 500}'

The response is `{"token": "..."}`. It creates a fresh user with that profile. Use the token as
`Authorization: Bearer <token>` on the API and on the MCP endpoint.

Accepted diets: `veg`, `jain`, `eggetarian`, `nonveg`. Cities: Bengaluru, Mumbai, Delhi, Hyderabad,
Chennai, Pune.

## Endpoints so far

| Method and path | Purpose |
|---|---|
| `GET /health` | service and database status |
| `GET /api/meta` | diets, allergens, cities and localities for forms |
| `POST /api/auth/signup` | create an account with a profile, returns a token |
| `POST /api/auth/login` | log in, returns a token |
| `POST /api/auth/logout` | revoke the current token |
| `GET /api/me` | current user and profile |
| `PUT /api/me/profile` | update diet, allergens, budget and address |
| `POST /api/eval/token` | create a fresh test user and return a bearer token |

## Run the tests

The tests use their own database named after yours with `_test` added, created automatically.

    cd backend
    uv run pytest
    uv run ruff check .
