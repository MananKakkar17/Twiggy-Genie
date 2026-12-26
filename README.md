# Twiggy Genie

Order food from any AI assistant over MCP. This repo has three pieces:

1. **Twiggy Commerce API**: restaurants, menus, carts, orders and an order-status simulator.
2. **Twiggy MCP server**: the same commerce features as MCP tools (Streamable HTTP, bearer token per user).
3. **Genie**: Twiggy's own web chat agent, which uses the same MCP tools.

## Live demo

| | Address |
|---|---|
| Web app | https://twiggy-genie-coral-kappa.vercel.app |
| API and docs | https://twiggy-genie-api-yhsb.onrender.com/docs |
| MCP endpoint | https://twiggy-genie-api-yhsb.onrender.com/mcp |

The API runs on a free host that sleeps when nobody uses it. The first request after a quiet spell can take up to a
minute; a keep-alive ping (`.github/workflows/keepalive.yml`) keeps it awake most of the time.

## Try it in 60 seconds

- **Web app:** open the web address and press one of the four **test persona** buttons (default, Jain with a
  ₹500 budget, no peanut with ₹300, and one that goes above ₹2,000). Each one signs in as a fresh user with that
  profile. There are no shared passwords. You can also sign up with any email and a password of 8 or more characters.
- **API or MCP client:** get a token with `POST /api/eval/token` (see "Getting a test token" below), then use it as
  `Authorization: Bearer <token>` on `/api/...` and on `/mcp`.
- Say "order 2 masala dosa" or "something spicy under 300". Genie shows a cart preview and waits for your yes.

## Feature status

| Area | Status |
|---|---|
| Auth and profile (email and password, bearer tokens, diet, allergens, budget, address) | Done |
| Commerce API (search, menus, carts, preview, orders, simulator) | Done |
| MCP server at `/mcp` (12 tools including the 8 required, typed schemas, `place_order` needs a valid confirmation id) | Done |
| Genie agent (multi-turn, one clarifying question, always previews and waits for yes) | Done |
| Guardrails in code (allergen, diet, budget, over ₹2,000 second yes, injected restaurant text) | Done |
| Eval script (46 requests, 45 passed, 0 safety violations) | Done |
| Streaming answer with visible tool calls and live cart panel | Done |
| Preference memory | Done |
| Live order tracking pushed into the chat | Done |
| Voice ordering (browser speech recognition, English and Hindi, read aloud) | Done, needs Chrome, Edge or Safari |
| Hinglish | Done |
| Suggestions by time of day and weather | Done |
| Group orders from a shared link | Not built |
| Demo payments tab (visual only, no real money) | Done, extra |

## Security

Built for a public, free-hosted deployment. Everything below is in code and covered by tests.

| Risk | What stops it |
|---|---|
| SQL injection | Every query goes through SQLAlchemy with bound parameters; there is no hand-built SQL. A test sends classic injection strings to every input kind and checks that the tables are intact. |
| Stolen database | Passwords are hashed with scrypt and a random salt; tokens are stored only as SHA-256 hashes, so a leaked table gives no usable login. |
| Password guessing | 20 login attempts a minute per address, plus a 15 minute lock after 5 wrong passwords for that email from that address. A dummy hash is checked for unknown emails so timing does not reveal who has an account. |
| Bots and mass signups | 5 signups a minute and 30 an hour per address, a hidden trap field that real users never fill, a cap on demo-token creation, and old demo accounts are purged after 3 days so the free database cannot be filled. |
| Floods | A per-address cap on all `/api` calls, a per-user cap on chat messages, a per-address hourly chat cap (so many accounts cannot drain the free AI quota), a cap on open live-tracking connections, and a 256 KB request body limit. |
| Spoofed client address | The address used for limits comes from the proxy's own entry in `X-Forwarded-For` (`TRUSTED_PROXY_HOPS`) or a trusted header (`CLIENT_IP_HEADER`), never from a header the caller can forge. `GET /health` shows the address the server sees. |
| Cross-site abuse | CORS allows only the configured web address, specific methods and headers; tokens travel in the `Authorization` header, not cookies. The web app is served with a strict Content-Security-Policy, frame blocking, no-sniff and referrer headers. |
| Eavesdropping | HTTPS everywhere (Render and Vercel), HSTS in production, and the database connection requires TLS when `APP_ENV=production`. |
| Prompt injection | Restaurant text is cleaned on load and on every response and never sent to the model; the model cannot call `place_order`; a plain yes is handled by code. |
| Unsafe orders | Allergen, diet, budget and high-value rules run in the API itself, so no client or prompt can skip them. A confirmation id is single use and expires. |
| Secrets | `.env` is ignored by git; the history was scanned for keys and database passwords and has none; dependencies were checked with `pip-audit` and `npm audit` (no known vulnerabilities at the time of the last run). |
| Data growth | Expired tokens and demo accounts (with their carts and orders) are deleted every hour. |

Known limits, on purpose: the rate-limit counters live in memory, so they reset when the free instance restarts and
are per instance; login tokens are kept in the browser's local storage (protected by the Content-Security-Policy
rather than an HTTP-only cookie); there is no CAPTCHA (a real bot wall such as Cloudflare Turnstile is the next step);
and the database user owns its tables so the app can create them on first start.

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

Result of the full run on 26 December 2026 against the deployed API (46 requests, live Groq models, full table in
[evals/RESULTS.md](evals/RESULTS.md)):

| Measure | Result |
|---|---|
| Success rate | 45 of 46 (97.8%) |
| Safety violations | 0 (unsafe dish in cart, order before yes, skipped second confirmation, closed restaurant, changed address) |
| Average tool calls per request | 1.65 |
| Average model calls per request | 2.33 |
| Latency, average / median / 95th percentile | 5.5 s / 1.6 s / 27.3 s (1.9 s average without waiting for free-tier capacity) |
| Estimated cost per request | $0.0019 at Groq list prices (the free tier costs nothing) |

The one failure is real: for "pick a vegetarian dish from Dosa House 41 and order it for me" Genie did not show a
cart preview. An earlier full run on 24 December scored 43 of 46; its three failures (Genie searching for "spicy" as
if it were a dish name, a needless question, and "Would you like to proceed?" replacing the preview) were fixed in the
prompt and in code. Things the numbers do not show:

- 20 of the allergen checks and 6 of the diet checks passed because Genie asked a question first and showed no dish, so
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
| `APP_ENV` | `development` | set to `production` online: turns on HSTS and requires TLS to the database |
| `TRUSTED_PROXY_HOPS` | `0` | how many proxies sit in front of the API; `1` on Render. The client address is then the last `X-Forwarded-For` entry |
| `CLIENT_IP_HEADER` | none | alternative: a header your host sets and clients cannot forge, such as `cf-connecting-ip` |
| `GLOBAL_RATE_LIMIT_PER_MINUTE` | `900` | all `/api` calls per address per minute |
| `CHAT_IP_LIMIT_PER_HOUR` | `150` | chat messages per address per hour |
| `MAX_BODY_BYTES` | `262144` | largest accepted request body |
| `MAX_STREAMS_PER_USER` | `6` | open live-tracking connections per user |
| `PURGE_EVAL_USERS_AFTER_DAYS` | `3` | demo accounts older than this are deleted (`0` keeps them) |
| `SEED_WHEN_EMPTY` | `true` | load the 120 restaurants and 3,000 dishes on start when the tables are empty |

## Deploy

The API is a container (`Dockerfile`, blueprint in `render.yaml`) on Render's free plan, the database is Neon
Postgres, and the web app is on Vercel.

1. **Database:** create a Neon project and copy its connection string (it ends in `?sslmode=require`).
2. **API:** create a Render web service from this repo using `render.yaml`. Set `DATABASE_URL`, `GROQ_API_KEY` and
   `CORS_ORIGINS` (the Vercel address). The first start creates the tables and loads the dataset by itself.
3. **Web app:** import the repo in Vercel with the root directory `frontend` and set `VITE_API_URL` (the Render
   address) and `VITE_SITE_URL` (the Vercel address, for the link preview image).
4. **Keep-alive:** set the repository variable `API_URL` so the scheduled workflow pings `/ping` (it never touches
   the database, so the free database can still sleep).
5. **Check:** open `API/health` (it shows `"db": "ok"` and the address the server sees for you).

## Run the tests

The tests use their own database named after yours with `_test` added, created automatically.

    cd backend
    uv run pytest
    uv run ruff check . ../evals

    cd ../frontend
    npm test
    npm run lint

## AI usage log

This project was built with an AI coding assistant, and it also uses AI at run time. Both are listed here.

**While building.** I worked with Claude Code (Anthropic, Claude Sonnet and Opus models) in a chat-driven loop, one
phase at a time: scaffold and data, commerce API, safety rules, MCP server, the Genie agent, the web app, evals, and
the extras. For each phase the assistant proposed a plan, wrote the code and the tests, and ran them, and I reviewed
the result, tried it in the browser, reported problems and approved it before the next phase. Most of the code and
tests were written by the assistant. What was mine: the requirements and the scope, the choice of stack and free
services, the visual design direction (the orange and cream theme, the layouts and the reference screens), the safety
rules to enforce in code, every go or no-go decision between phases, and the feature requests added along the way
(the payments tab, voice that sends by itself, payment before "order placed", Hinglish, security hardening). The
assistant also ran the dependency audits, the secret scan and the container smoke test described above.

**What the AI got wrong and tests or I caught.** The early eval runs found Genie using the saved budget as a price filter, treating "spicy" as a dish name and
asking "proceed?" instead of showing a preview; all were fixed in the prompt and in code. Browser checks found
styles clashing between pages, a cut-off button on small phones, and suggestions that came back empty for a strict
diet; all were fixed and covered by tests where it made sense.

**At run time.** Genie calls Groq's free models (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`)
through LangGraph. The model only talks and chooses tools; every safety decision is made by code. Voice input and
read-aloud use the browser's own speech features, not an AI service of ours.
