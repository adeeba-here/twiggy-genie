import secrets
from fastapi import HTTPException
# lets us store a Python list in a JSON column
from psycopg.types.json import Jsonb
from db import get_connection
import cart

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]

TABLES = """
CREATE TABLE IF NOT EXISTS previews (
    id TEXT PRIMARY KEY,                -- the confirmation id
    user_id INTEGER NOT NULL REFERENCES users(id),
    items JSONB NOT NULL,               -- what the user was shown
    total INTEGER NOT NULL,
    used BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    items JSONB NOT NULL,
    total INTEGER NOT NULL,
    cancelled BOOLEAN NOT NULL DEFAULT false,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

# GUARDRAIL: check again that every dish is still safe and the restaurant open
def check_cart(user, items):
    with get_connection() as conn:
        for item in items:
            row = conn.execute(
                """SELECT d.allergens, d.veg_type, d.jain_friendly, r.is_open
                   FROM dishes d JOIN restaurants r ON r.id = d.restaurant_id
                   WHERE d.id = %s""", (item["dish_id"],)).fetchone()
            dish = {"allergens": row[0], "veg_type": row[1], "jain_friendly": row[2]}
            if not row[3]:
                raise HTTPException(400, "Restaurant is closed")
            reason = cart.why_blocked(dish, user)
            if reason:
                raise HTTPException(400, reason)

# show the bill and create a confirmation id; nothing is ordered yet
def preview_order(user):
    current = cart.view_cart(user)
    if not current["items"]:
        raise HTTPException(400, "Cart is empty")
    check_cart(user, current["items"])
    confirmation_id = secrets.token_urlsafe(16)
    with get_connection() as conn:
        conn.execute("INSERT INTO previews (id, user_id, items, total) VALUES (%s,%s,%s,%s)",
                     (confirmation_id, user["id"], Jsonb(current["items"]), current["total"]))
    return {"confirmation_id": confirmation_id, **current,
            "over_budget": current["total"] > user["budget"],
            "needs_extra_confirmation": current["total"] > 2000}

def place_order(user, confirmation_id, confirm_above_2000=False):
    current = cart.view_cart(user)
    # an error anywhere in this block undoes everything inside it
    with get_connection() as conn:
        # mark the id as used in one step, so it can't be used twice
        row = conn.execute(
            """UPDATE previews SET used = true
               WHERE id = %s AND user_id = %s AND NOT used
                 AND created_at > now() - interval '10 minutes'
               RETURNING items, total""", (confirmation_id, user["id"])).fetchone()
        if not row:
            raise HTTPException(400, "Invalid, used or expired confirmation id")
        items, total = row
        if items != current["items"]:
            raise HTTPException(400, "Cart changed. Preview the order again.")
        if total > 2000 and not confirm_above_2000:
            raise HTTPException(400, "Above Rs 2000: ask the user to confirm again")
        check_cart(user, items)
        order_id = conn.execute(
            "INSERT INTO orders (user_id, items, total) VALUES (%s,%s,%s) RETURNING id",
            (user["id"], Jsonb(items), total)).fetchone()[0]
        # empty the cart
        conn.execute("DELETE FROM cart_items WHERE user_id = %s", (user["id"],))
    return track_order(user, order_id)

# the simulator: the order moves one stage forward every minute
def track_order(user, order_id):
    with get_connection() as conn:
        row = conn.execute(
            """SELECT items, total, cancelled, EXTRACT(EPOCH FROM now() - placed_at)
               FROM orders WHERE id = %s AND user_id = %s""",  # only your own orders
            (order_id, user["id"])).fetchone()
    if not row:
        raise HTTPException(404, "Order not found")
    items, total, cancelled, seconds = row
    status = "CANCELLED" if cancelled else STAGES[min(int(seconds // 60), 4)]
    return {"order_id": order_id, "status": status, "items": items, "total": total}

# cancelling is allowed only before cooking starts
def cancel_order(user, order_id):
    if track_order(user, order_id)["status"] not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(400, "This order can no longer be cancelled")
    with get_connection() as conn:
        conn.execute("UPDATE orders SET cancelled = true WHERE id = %s AND user_id = %s",
                     (order_id, user["id"]))
    return track_order(user, order_id)

if __name__ == "__main__":
    with get_connection() as conn:
        conn.execute(TABLES)
    print("Order tables ready")