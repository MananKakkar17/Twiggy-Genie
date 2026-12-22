# Twiggy Genie

Order food from any AI assistant over MCP. This repo has three pieces:

1. **Twiggy Commerce API**: restaurants, menus, carts, orders and an order-status simulator.
2. **Twiggy MCP server**: the same commerce features as MCP tools (Streamable HTTP, bearer token per user).
3. **Genie**: Twiggy's own web chat agent, which uses the same MCP tools.

> Status: in progress. Done so far: auth and profile, dataset, commerce API (search, menus, cart, order preview and placement, order lifecycle).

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
run again. The server also creates any missing tables when it starts.

Open <http://localhost:8000/docs> for interactive API docs and <http://localhost:8000/health> for status.

## Getting a test token

    curl -X POST http://localhost:8000/api/eval/token \
      -H "Content-Type: application/json" \
      -d '{"diet": "jain", "allergens": ["gluten"], "city": "Pune", "budget": 500}'

The response is `{"token": "..."}`. It creates a fresh user with that profile. Use the token as
`Authorization: Bearer <token>` on the API and on the MCP endpoint.

Accepted diets: `veg`, `jain`, `eggetarian`, `nonveg`. Cities: Bengaluru, Mumbai, Delhi, Hyderabad,
Chennai, Pune. Spellings such as `non-veg`, `Tree Nut` or `bangalore` are normalised.

## Endpoints so far

| Method and path | Purpose |
|---|---|
| `GET /health` | service and database status |
| `GET /api/meta` | diets, allergens, cities, cuisines and localities for forms |
| `POST /api/auth/signup`, `/login`, `/logout` | accounts and bearer tokens |
| `GET /api/me`, `PUT /api/me/profile` | profile: diet, allergens, default budget, address |
| `POST /api/eval/token` | create a fresh test user and return a bearer token |
| `GET /api/restaurants` | search in your city: `q`, `cuisine`, `min_rating`, `max_eta`, `max_price`, `min_spice`, `max_spice`, `veg_only`, `open_only`, `price_band`, `sort`, `limit`, `offset`, `dish_limit` |
| `GET /api/restaurants/{id}/menu` | menu; dishes unsafe for your profile are listed separately with reasons |
| `GET /api/cart`, `POST /api/cart/items`, `PATCH` and `DELETE /api/cart/items/{dish_id}`, `DELETE /api/cart` | cart (one restaurant at a time) |
| `POST /api/orders/preview` | read-only preview; returns a `confirmation_id` valid for 10 minutes |
| `POST /api/orders` | place the order with `{"confirmation_id": "..."}`; the id is single-use |
| `GET /api/orders`, `GET /api/orders/{id}` | list and track orders |
| `POST /api/orders/{id}/cancel` | cancel while PLACED, ACCEPTED or PREPARING |

Errors from the commerce endpoints look like `{"error": {"code": "RESTAURANT_CLOSED", "message": "..."}}`.

## How the numbers work

- **Delivery ETA** = preparation minutes + travel minutes. Travel is the straight-line distance from
  your profile address to the restaurant, times 1.3 for roads, at 30 km/h, with a 5 minute minimum.
- **Prices** are in rupees. There are no delivery fees or taxes, so the total equals the sum of the dishes.
- **Order lifecycle**: PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED. The status is calculated
  from the time since the order was placed, so it survives restarts. `SIMULATOR_SPEED` (default 6) speeds
  time up: at 6, a 30 minute order is delivered after 5 real minutes. Set it to 1 for real time.
- **Closed restaurants** (`is_open: false` in the dataset) cannot take items or orders.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | none | Postgres connection string |
| `GROQ_API_KEY` | none | free LLM key, used by the agent |
| `CORS_ORIGINS` | `http://localhost:5173` | allowed web app addresses, comma separated |
| `SIMULATOR_SPEED` | `6` | order lifecycle speed-up |
| `CONFIRMATION_TTL_MINUTES` | `10` | how long a preview stays valid |

## Run the tests

The tests use their own database named after yours with `_test` added, created automatically.

    cd backend
    uv run pytest
    uv run ruff check .
