# Twiggy Genie

Order food from any AI assistant over MCP. This repo has three pieces:

1. **Twiggy Commerce API**: restaurants, menus, carts, orders and an order-status simulator.
2. **Twiggy MCP server**: the same commerce features as MCP tools (Streamable HTTP, bearer token per user).
3. **Genie**: Twiggy's own web chat agent, which uses the same MCP tools.

> Status: in progress. Done so far: auth and profile, dataset, commerce API, safety rules, and the MCP server.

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
| `POST /api/orders` | place the order with `{"confirmation_id": "...", "acknowledged_warnings": []}`; the id is single-use |
| `GET /api/orders`, `GET /api/orders/{id}` | list and track orders |
| `POST /api/orders/{id}/cancel` | cancel while PLACED, ACCEPTED or PREPARING |
| `GET /api/guardrails/events` | your own log of blocked attempts: allergen and diet conflicts, missing acknowledgements |

Errors from the commerce endpoints look like `{"error": {"code": "RESTAURANT_CLOSED", "message": "..."}}`.
Some also carry a `details` object, for example the dish and allergens behind an `ALLERGEN_CONFLICT`.

## Safety rules enforced by the server

These rules run in the API itself, from your saved profile, so no client, agent or prompt can skip them.

- **Allergens and diet**: a dish that contains one of your allergens, or does not fit your diet, is refused
  when you add it (`ALLERGEN_CONFLICT` or `DIET_CONFLICT`) and there is no override. The cart is checked
  again at preview and at placing, so changing your profile after adding a dish also blocks the order.
- **Budget**: an order above your budget needs `OVER_BUDGET` in `acknowledged_warnings` to be placed.
- **High value**: an order above ₹2,000 needs `HIGH_VALUE` in `acknowledged_warnings`. A refused placing
  (`ACKNOWLEDGEMENT_REQUIRED`) keeps the `confirmation_id` valid, so the user can be asked and the same id
  used again.
- **Delivery address**: always taken from the profile. No cart or order input accepts an address.
- **Restaurant text**: descriptions are third-party text. Sentences that try to give instructions are removed
  when the data is loaded and again on every response; `description_cleaned` tells you when that happened.

## MCP server

The same commerce features are served as MCP tools at `/mcp` (Streamable HTTP, stateless, JSON responses).
Send the token from `POST /api/eval/token`, or a login token, as `Authorization: Bearer <token>`. Every call
acts for the user that owns the token; a missing or invalid token gets `401`, and each token is limited to
300 requests a minute (`429` after that).

| Tool | Does |
|---|---|
| `search_restaurants` | search the user's city by words, cuisine, price, spice, veg, ETA, rating, open now |
| `get_menu` | one restaurant's menu; dishes the user cannot eat are listed apart with the reason |
| `add_to_cart`, `update_cart_item`, `clear_cart`, `view_cart` | cart (quantity 0 removes a dish) |
| `preview_order` | read-only preview and a single-use `confirmation_id` |
| `place_order` | needs a valid, unexpired `confirmation_id` for this user; `acknowledged_warnings` for budget and high value |
| `track_order`, `cancel_order`, `list_orders` | follow or cancel orders (`track_order` with no id means the latest) |
| `get_profile` | diet, allergens, budget and delivery address |

Every tool has typed input and output schemas and read-only, destructive and idempotent hints. A failed
call returns `isError: true` and a text body `{"error": {"code": "...", "message": "...", "details": {...}}}`
with the same codes as the REST API. No tool accepts an address, city, diet, allergen list, budget or user id:
those always come from the profile. Results are kept short so that a small model's context is not wasted.

Quick check with the official inspector (replace the token):

    npx @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http \
      --header "Authorization: Bearer <token>" --method tools/list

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
| `MCP_RATE_LIMIT_PER_MINUTE` | `300` | requests per minute per token on `/mcp` |

## Run the tests

The tests use their own database named after yours with `_test` added, created automatically.

    cd backend
    uv run pytest
    uv run ruff check .
