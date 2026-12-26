# Twiggy Genie

Order food by chat or voice, or from any MCP-capable assistant. Built for India AI Open, Round 2 (AI Engineer, Build).

- **Live app:** https://twiggy-genie-jqkz.onrender.com
- **API docs:** https://twiggy-genie-jqkz.onrender.com/docs
- **MCP endpoint:** https://twiggy-genie-jqkz.onrender.com/mcp (Streamable HTTP)

The app runs on a free host, so the first request after a quiet period can take about a minute.

## Features
- Sign up and log in with address, diet, allergies and budget
- Restaurant and dish search, carts, orders and an order status simulator
- 9 MCP tools with per-user bearer tokens
- Genie chat agent with visible tool calls, a live cart and a confirmation step
- Voice input and spoken replies (Chrome or Edge)

## Get a test token

```bash
curl -X POST https://twiggy-genie-jqkz.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Send it to `/mcp` as the header `Authorization: Bearer <token>`. In MCP Inspector, choose Streamable HTTP, enter the MCP URL and add that header.

## MCP tools
`search_restaurants`, `get_menu`, `search_dishes`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`

`search_dishes` is an addition to the required set, so the agent can find a dish without opening menus one by one.

## Run locally
Needs Python 3.10+, a Postgres database and a Gemini API key.

```bash
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Create `.env`:

```
DATABASE_URL=postgresql://...
GEMINI_API_KEY=...
GEMINI_MODELS=gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.8-flash
```

Create the tables, load the data and start the app, in this order:

```bash
python seed.py
python auth.py
python cart.py
python orders.py
uvicorn main:app
```

## Evals
With the app running: `python evals.py` (or pass a server URL). It runs 30 of the 40 sample intents and checks each cart against the dataset.

| Metric | First run | Latest run |
|---|---|---|
| Task success | 13/30 | 25/30 |
| Constraint violations | 0 | 0 |
| Average tool calls | 1.8 | 2.4 |
| Average latency | 9.2 s | 17.5 s |
| Average tokens | 4054 | 5858 |
| Cost (free tier) | Rs 0 | Rs 0 |

Notes on these numbers:
- The latest run had 2 server errors, counted here as failures. Its averages cover the other 28.
- The evaluator was corrected between runs. Four intents ask for something no safe, open restaurant in that city sells, so the right answer is to say so. With the corrected rule, the first run would score 17/30.
- The other 3 failures are "jain food, gluten free", where Genie suggested a dish but did not add it to the cart.
- The runs were made locally. Prompt and search changes made after the latest run are not reflected.
- ## Tests
`pip install pytest`, then `pytest` (guardrail rules; needs `.env`).

## What I'd do next
Streaming replies, saved chat history, order preferences from past orders, and live tracking in the chat.


## Built with AI assistance
I built this with AI coding help. The front end in particular was AI-generated, as my focus is the backend.