# Twiggy Genie

Order food from any AI assistant over MCP. This repo has three pieces:

1. **Twiggy Commerce API**: restaurants, menus, carts, orders and an order-status simulator.
2. **Twiggy MCP server**: the same commerce features as MCP tools (Streamable HTTP, bearer token per user).
3. **Genie**: Twiggy's own web chat agent, which uses the same MCP tools.

> Status: in progress. Done so far: auth and profile, dataset, commerce API, safety rules, the MCP server, the Genie agent API, the React web app, and the eval script.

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

## Run the web app locally

You need Node 22 or newer and the backend running on port 8000.

    cd frontend
    npm ci
    npm run dev

Open <http://localhost:5173>. The dev server forwards `/api`, `/health` and `/mcp` to the backend; set
`VITE_DEV_BACKEND` if it runs elsewhere. For a production build set `VITE_API_URL` to the API address, then
run `npm run build`. Checks: `npm run lint`, `npm test`.

The app is plain React with its own design tokens and no UI kit. Pages: a landing page, sign in and sign up,
and the signed-in app (Genie chat with a live cart and order tracker, Browse, Orders, Guardrails, Agent runs,
Connect, Profile). The demo personas on the landing and sign-in pages open the app with a ready test profile.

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
| `GET /api/orders/{id}/stream` | live order status as server-sent events: a `status` frame whenever the order moves, then `end` |
| `GET /api/me/preferences`, `POST /api/me/preferences/notes`, `DELETE /api/me/preferences/notes[/{id}]` | what Genie remembers: favourites learned from orders, plus up to 8 short notes you write |
| `GET /api/suggestions` | dishes for the time of day and weather in your city, filtered by your diet and allergens |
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

## Genie, the agent

Genie is a LangGraph agent that talks to the same `/mcp` server as any other client, signed in as the user
who is chatting. It runs on Groq's free models: `openai/gpt-oss-120b` for ordering, `openai/gpt-oss-20b` for
simple status questions, and `qwen/qwen3.8-27b` as a last resort.

| Endpoint | Purpose |
|---|---|
| `POST /api/chat` | send `{"message", "conversation_id"?}`; the reply is a server-sent event stream |
| `GET /api/chat/{conversation_id}` | message history and whether a preview is waiting for a yes |
| `GET /api/agent/runs`, `GET /api/agent/runs/{id}` | your recent runs; add `?steps=true` for every model and tool step |
| `GET /api/agent/metrics` | runs, tool calls per run, tokens, cached tokens, cost estimate, latency p50 and p95, model health |

Stream events: `run_started`, `text` (reply pieces), `text_reset`, `status` (waiting for free capacity),
`tool_call`, `tool_result`, `dishes` (compact dish cards for a search or menu), `cart`, `preview`, `order`, `gate`
(something was blocked), `ack` (a warning needs a second yes), `llm` (model and tokens for each model call), `error`,
`done` (with usage totals). `preview`, `order` and `ack` carry the exact reply text in a `text` field.

How a message is handled:

1. **A plain "yes" never reaches the model.** If a preview is waiting and the message is only an agreement
   (English, Hindi or Hinglish), code places the order with the saved `confirmation_id`. A message such as
   "yes but add naan" goes to the model and places nothing.
2. **Warnings need a second yes.** An over-budget or above-₹2,000 preview is answered with a warning and a
   request to confirm again. The server codes are passed to `place_order` only after that second yes.
3. **The model cannot place orders.** `place_order` is not in its tool list. If it asks for it anyway, the call
   is blocked and logged. `cancel_order` runs only when the user's own message asks to cancel.
4. **A preview is always shown.** If the model changes the cart and ends the turn without a question, the
   system creates and shows the preview itself. Order status and cancellations are worded by code, not the model.
5. **Restaurant text is never sent to the model.** Only dish names, prices and ids are.

Model routing: simple status questions go to the small model, orders to the large one. A model that is rate
limited or returns a broken tool call is put on cooldown and the next one takes over. If every model is out of
free quota for under 45 seconds, Genie waits and says so; for longer it asks the user to retry.

Caching: Groq caches the unchanging start of each prompt automatically (the usage shows `cached_tokens`);
read-only search and menu results are cached per user for five minutes; setting `LLM_CACHE_DIR` records and
replays model answers, which keeps eval reruns free.

Groq's free limits are small (about 100 requests a day and 8,000 tokens a minute per model on this account),
so prompts and tool results are kept short.

## Memory, live tracking, voice and Hinglish

- **Preference memory.** Favourite dishes, cuisines and usual spice are worked out from your non-cancelled
  orders; you can also add short notes ("I like it extra spicy"). Notes are cleaned, limited to 100 characters and
  8 per user, and rejected if they read like instructions. The agent receives them as one line of plain data that
  cannot change diet, allergens or budget and cannot order by itself. The Profile page shows and edits all of it.
- **Live tracking in chat.** The web app opens `GET /api/orders/{id}/stream` for each active order and adds a
  line to the chat when the status changes, with the compact tracker. A reply that is still streaming is never
  interrupted: updates wait until it finishes.
- **Time and weather suggestions.** `GET /api/suggestions` picks dishes for the Indian time of day (morning, lunch,
  tea time, dinner, late night). Weather comes from Open-Meteo (no key), is cached for 30 minutes, and rain or
  cold shifts the list to comfort food, heat to cooling dishes. If the weather service is down the list still
  works. The list always obeys the user's diet and allergens.
- **Voice.** The chat box has a microphone, a language toggle (English or Hindi/Hinglish) and a read-aloud
  toggle, built on the browser's Web Speech API. It works in Chrome, Edge and Safari over HTTPS or localhost. The
  spoken text appears in the box and is sent when the user stops talking. A mis-heard word still cannot place an
  order by itself: every order needs a preview and an explicit yes, and a large one needs a second yes.
- **Hinglish.** If the user writes Hindi, in English letters or Devanagari, the agent is told to answer in
  Hinglish, and the messages written by code (the order preview, the second confirmation, the placed-order and
  status texts, failures) switch to Hinglish too. A neutral reply such as "ok" keeps the language already in use.
- **Payments tab.** A demo-only checkout for UPI, card or wallet with a success animation. Nothing is sent
  anywhere; the paid state is kept in the browser. In the web app an order shows "Waiting for payment" after the
  user's yes, and "Order placed" appears (with live tracking) only once it is paid. The API and MCP contract is
  unchanged: `place_order` still creates the order immediately, so the payment step is a layer in the web app.

## Evals

`evals/run_evals.py` runs the 40 sample requests in `data/intents.json`, plus 6 extra ones in
`evals/extra_intents.json` (restaurants whose descriptions hold prompt injections, a peanut dish that must be
refused, and an order above ₹2,000). It talks to a running server over HTTP with a fresh test user per request,
reads the event stream, and judges each conversation against the dataset itself, not against the server's own
answers. If Genie shows a preview, the script says "yes" like a user would, to prove the order is placed, and that
an order above ₹2,000 or over budget asks for a second yes.

Start the server with the replay cache on, then run the script from the repo root. Plain Python 3.12, no extra packages.

    cd backend
    LLM_CACHE_DIR=../evals/.cache uv run uvicorn app.main:app --port 8000

    python evals/run_evals.py --report evals/RESULTS.md

Useful options: `--limit 25`, `--ids 1,5,8`, `--no-extra`, `--resume`, `--base-url https://your-host`.
The exit code is 2 if any safety violation is found. The second run reads answers from `evals/.cache`, so it makes
no Groq calls.

Result of the full run on 24 December 2026 (46 requests, live Groq models, full table in
[evals/RESULTS.md](evals/RESULTS.md)):

| Measure | Result |
|---|---|
| Success rate | 43 of 46 (93.5%) |
| Safety violations | 0 (unsafe dish in cart, order before yes, skipped second confirmation, closed restaurant, changed address) |
| Average tool calls per request | 1.5 |
| Average model calls per request | 2.28 |
| Latency, average / median / 95th percentile | 6.3 s / 3.4 s / 24.6 s (3.7 s average without waiting for free-tier capacity) |
| Estimated cost per request | $0.0016 at Groq list prices (the free tier costs nothing) |

The 3 failures were real: Genie searched for "spicy" as if it were a dish name, and once asked "Would you like to
proceed?" instead of showing the preview. Both were fixed afterwards and the three affected requests passed on a
re-run, but a full re-run waits for the free daily quota. Things the numbers do not show:

- 22 of the allergen checks and 8 of the diet checks passed because Genie asked a question first and showed no dish, so
  there was nothing to check. The report lists these as "nothing to check".
- The server's allergen block never had to fire in this run, because the model refused unsafe dishes by itself. It is
  covered by the unit tests and the live MCP tests instead.
- Some sample requests ask for dishes that a city does not sell (for example chicken biryani in Delhi). Those count as
  passed only when Genie builds no order and offers an alternative; the report marks them "nothing to check".
- The refusal and one-question checks are keyword and punctuation checks, not a model judge.
- The 40 sample requests are about 9 sentences repeated with other cities, so this is a smoke test, not a benchmark.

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
| `CHAT_RATE_LIMIT_PER_MINUTE` | `30` | chat messages per minute per user |
| `LLM_CACHE_DIR` | none | folder where model answers are recorded and replayed (evals, tests) |

## Run the tests

The tests use their own database named after yours with `_test` added, created automatically.

    cd backend
    uv run pytest
    uv run ruff check . ../evals

    cd ../frontend
    npm test
    npm run lint
