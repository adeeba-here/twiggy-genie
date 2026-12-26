# Architecture

## Overview

```mermaid
flowchart LR
  B[Chat page<br>index.html] -->|/api/chat| G[Genie agent<br>agent.py]
  G -->|tool choice| L[Gemini<br>llm.py]
  G -->|MCP + user token| M[MCP server /mcp<br>mcp_server.py]
  X[External MCP client] -->|MCP + user token| M
  B -->|cart buttons| R[REST API<br>main.py]
  M --> C[Commerce logic<br>search, cart, orders]
  R --> C
  C --> D[(Postgres on Neon)]
```

Everything runs in one FastAPI service. Genie calls the same MCP server, over HTTP, that external assistants use, and the REST API calls the same Python functions. So the safety rules are written once.

## Files
| File | Job |
|---|---|
| `main.py` | Web routes; mounts the MCP server |
| `auth.py` | Users, password hashing, tokens |
| `search.py` | Restaurant search and delivery time |
| `cart.py` | Menus, dish search, cart, safety checks |
| `orders.py` | Preview, place, track, cancel |
| `mcp_server.py` | Tools, their schemas and token checking |
| `agent.py` | Agent loop and its guardrails |
| `llm.py` | Gemini with fallback models |
| `seed.py`, `db.py` | Data loading and database connection |

## Data model
`restaurants`, `dishes`, `users`, `tokens`, `cart_items` (one row per user and dish), `previews`, `orders`.

## Order flow
1. `preview_order` saves the cart and total with a random confirmation id.
2. `place_order` accepts that id only if it belongs to the user, is unused, is under 10 minutes old and the cart is unchanged.
3. The status moves one stage per minute, calculated from the time the order was placed. Cancelling works only in PLACED or ACCEPTED.

## Guardrails in code
| Risk | Rule | Where |
|---|---|---|
| Allergen or wrong diet | Hidden from menus and dish search, refused by the cart, rechecked at preview and order | `cart.py`, `orders.py` |
| Closed restaurant | Left out of search, refused by cart and order | `search.py`, `cart.py`, `orders.py` |
| Order without preview | Confirmation id required | `orders.py` |
| Agent orders without a yes | The preview must come from an earlier message and the new message must start with an approval word | `agent.py` |
| Above Rs 2000 | Server requires a flag; Genie asks a second time and sets it in code | `orders.py`, `agent.py` |
| Allergy mentioned in chat | Added to the profile | `agent.py` |
| Injected restaurant text | Descriptions are never returned by any tool; the model is also told tool results are data | `search.py`, `agent.py` |

Deciding whether to ask or act is left to the model, guided by the system prompt: ask one question if the request is vague, otherwise add the best match and preview it.

## Choices and trade-offs
- **One service:** simple to deploy, but everything restarts together.
- **Chat history in memory:** simple, but lost on restart.
- **Stateless MCP:** restarts don't break client connections.
- **Plain HTML and JavaScript:** no build step.
- **Delivery time:** preparation time plus straight-line distance at 20 km/h, an estimate.

## Limits
- External MCP clients control their own chat, so the server cannot prove the person said yes, including for the above Rs 2000 flag.
- Allergy and approval detection in chat use simple text patterns.
- Replies are not streamed.