# Architecture

Twiggy Genie is one FastAPI service that does three jobs, plus a React web app.

1. A **commerce API** (restaurants, menus, carts, orders, a status simulator).
2. An **MCP server** at `/mcp` that exposes the same features as tools.
3. The **Genie agent**, a LangGraph program that reads the user's message, calls the MCP tools, and streams its work to the browser.

The idea that shapes everything: **code decides, the model talks.** Every safety rule runs in the API, so no client, prompt or model mistake can break it.

## System

```mermaid
flowchart LR
  subgraph Browser
    W[React web app<br/>Vercel]
  end
  subgraph Assistants
    C[Claude / ChatGPT / Gemini<br/>any MCP client]
  end
  subgraph Render["Render: one container"]
    API[REST API<br/>/api/*]
    MCP[MCP server<br/>/mcp]
    AG[Genie agent<br/>LangGraph]
    SIM[Order simulator<br/>status from time]
  end
  DB[(Neon Postgres)]
  G[Groq free models]

  W -- "HTTPS + bearer token" --> API
  W -- "SSE stream" --> AG
  C -- "Streamable HTTP + bearer token" --> MCP
  AG -- "MCP tool calls as the user" --> MCP
  AG -- "chat completions" --> G
  API --> DB
  MCP --> DB
  AG --> DB
  API --- SIM
```

The agent calls the **same** `/mcp` endpoint that outside assistants use, signed in with the chatting user's own token. That means the web chat is a live test of the MCP server, and there is only one set of rules.

## Backend layout

| Folder | Role |
|---|---|
| `app/routers/` | HTTP endpoints: auth, profile, restaurants, cart, orders (including the live stream), chat, suggestions, guardrail log |
| `app/services/` | business logic: catalog search, cart, orders, preferences, suggestions, maintenance (seed and purge) |
| `app/domain/` | pure rules with no database: diet and allergen checks, guardrails, ETA, order lifecycle, text sanitising, cart fingerprint |
| `app/mcp_server/` | the 12 MCP tools, their typed schemas, bearer auth and rate limit |
| `app/agent/` | the LangGraph graph, prompts, model router, tool box, gate (yes detection), Hinglish texts, run recorder |
| `app/middleware.py`, `app/ratelimit.py`, `app/security.py` | security headers, body limit, rate limits, password and token hashing |
| `app/models.py`, `app/db.py`, `app/seed.py` | tables, connection, loading the dataset |

## One order, end to end

```mermaid
sequenceDiagram
  participant U as User
  participant W as Web app
  participant A as Genie (LangGraph)
  participant M as MCP tools
  participant D as Database
  U->>W: "order 2 masala dosa"
  W->>A: POST /api/chat (stream)
  A->>M: search_restaurants, add_to_cart
  M->>D: checks diet + allergens, writes cart
  A->>M: preview_order
  M->>D: stores a single-use confirmation id (10 min)
  A-->>W: preview card + "Reply yes"
  U->>W: "yes"
  Note over A: a plain yes is handled by code, the model is not asked
  A->>M: place_order(confirmation id)
  M->>D: re-checks everything, creates the order
  A-->>W: order created, waiting for payment
  W->>W: demo payment (visual only)
  W->>D: GET /api/orders/{id}/stream pushes each status change into the chat
```

Above ₹2,000 or over budget, the first yes gets a warning and a second yes is required; the warning codes are passed to `place_order` only after it.

## The agent graph

```mermaid
flowchart TD
  S([start]) --> I[intake<br/>detect language, plain yes?]
  I -->|new request| AG[agent<br/>model call]
  I -->|yes with warnings| ACK[ask second yes]
  I -->|yes| PL[place order]
  AG -->|tool calls| T[tools<br/>run via MCP, block place_order]
  T -->|more to do| AG
  T -->|preview ready| PR[present]
  T -->|too many steps| LIM[limit]
  AG -->|model finished the cart without a preview| AP[auto preview]
  AG -->|just talking| E([end])
  ACK --> E
  PL --> E
  PR --> E
  LIM --> E
  AP --> E
```

Model routing: simple status questions use the small model, orders the large one, with a third model as last resort. A model that is rate-limited or returns a broken tool call is put on cooldown and the next takes over. If every model is out of quota for under 45 seconds, Genie waits and says so.

## Data model

```mermaid
erDiagram
  USERS ||--|| PROFILES : has
  USERS ||--o{ ACCESS_TOKENS : signs_in_with
  USERS ||--|| CARTS : owns
  CARTS ||--o{ CART_ITEMS : holds
  RESTAURANTS ||--o{ DISHES : serves
  DISHES ||--o{ CART_ITEMS : added_as
  USERS ||--o{ ORDER_CONFIRMATIONS : previews
  ORDER_CONFIRMATIONS ||--o| ORDERS : becomes
  USERS ||--o{ ORDERS : places
  ORDERS ||--o{ ORDER_ITEMS : contains
  RESTAURANTS ||--o{ ORDERS : receives
  USERS ||--o{ GUARDRAIL_EVENTS : triggers
  USERS ||--o{ USER_NOTES : writes
  USERS ||--o{ CONVERSATIONS : chats_in
  USERS ||--o{ AGENT_RUNS : starts
  AGENT_RUNS ||--o{ AGENT_STEPS : records
```

Choices worth knowing:

- Restaurants and dishes keep the dataset's own ids (`R001`, `D0001`).
- `order_items` copies the dish name, price and allergens at order time, so history stays true if the menu changes.
- An order stores no status column that someone updates. The status is **calculated from the time since the order was placed** (`sim_speed` makes it faster), so it survives restarts and needs no background worker. The stored `status` is only a cache.
- Everything that belongs to a user is deleted with the user (`ON DELETE CASCADE`), which is also how old demo accounts are cleaned up.
- Tokens are stored as SHA-256 hashes; passwords as scrypt hashes.

## Security model

Layers, outside in: HTTPS and HSTS; strict headers on the web app (CSP, frame blocking) and on the API; CORS limited to the web address; per-address, per-user and per-token rate limits; a body size cap; bearer tokens with expiry and revocation; input validation on every request with pydantic; parameterised SQL only; TLS to the database; then the business rules (diet, allergens, budget, high value, single-use confirmation) inside the API. The model sits behind all of that: restaurant text is cleaned and never sent to it, and it has no tool that can place an order. Details and tests are listed in the README.

## Trade-offs

| Decision | Why | Cost |
|---|---|---|
| Rules in the API, model only talks | The rules cannot be talked around; easy to test | The model has less freedom; some phrasing is fixed text |
| A plain "yes" never reaches the model | A model could misread a yes; code cannot | A yes with extra words goes to the model and places nothing |
| Order status calculated from time | No worker, restarts are safe, tests can fake the clock | Status cannot be edited by hand |
| Agent uses the public MCP server | One implementation, real end-to-end test | An extra internal HTTP hop per tool call |
| Streaming over server-sent events | Works over plain HTTPS, easy through proxies, enough for one-way updates | Not for two-way messages; one open connection per stream |
| Rate limits in memory | No extra service on a free plan | Reset on restart; per instance only |
| Tokens in local storage | Simple, works with the MCP bearer model | A script injected into the page could read them; the Content-Security-Policy is the guard |
| Free Groq models | No cost | About 100 requests a day per model, so the agent has a daily ceiling and the eval cannot run often |
| Free hosting that sleeps | Costs nothing | First request after idle is slow; a keep-alive ping hides it |
| Payment is a visual step in the web app | Shows the checkout flow without real money | The server order exists from the "yes"; its clock starts then |
| Tables created at start-up, not migrations | Fewer moving parts for a short project | Changing an existing table needs a manual change |

## What I would do next

- Real migrations (Alembic) and a separate database role that cannot change tables.
- Move rate limits and the order stream to Redis so more than one instance can run.
- Group orders from a shared link (not built).
- A CAPTCHA such as Cloudflare Turnstile on sign-up, and cookie-based sessions with `HttpOnly`.
- A larger eval set with a model judge for the "asked one question" and "refused politely" checks.
