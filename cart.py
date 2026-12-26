from fastapi import HTTPException
from psycopg.rows import dict_row
from db import get_connection
from search import DIETS, distance_km

# one row per dish in a user's cart
TABLES = """
CREATE TABLE IF NOT EXISTS cart_items (
    user_id INTEGER NOT NULL REFERENCES users(id),
    dish_id TEXT NOT NULL REFERENCES dishes(id),
    quantity INTEGER NOT NULL,
    PRIMARY KEY (user_id, dish_id)   -- a dish appears only once per cart
);
"""

# GUARDRAIL: return why a dish is unsafe for this user, or None if it's fine
def why_blocked(dish, user):
    clash = set(dish["allergens"]) & set(user["allergens"])  # items in both lists
    if clash:
        return "Contains your allergen: " + ", ".join(clash)
    if dish["veg_type"] not in DIETS[user["diet"]]:
        return "Does not match your diet"
    if user["diet"] == "jain" and not dish["jain_friendly"]:
        return "Not Jain friendly"
    return None

# a restaurant's dishes, leaving out the unsafe ones
def get_menu(restaurant_id, user):
    with get_connection() as conn:
        dishes = conn.cursor(row_factory=dict_row).execute(
            "SELECT * FROM dishes WHERE restaurant_id = %s ORDER BY id",
            (restaurant_id,)).fetchall()
    return [d for d in dishes if not why_blocked(d, user)]

# search dishes across all open restaurants in the user's city
def search_dishes(user, keywords, min_spice=0, max_price=None, max_eta=None):
    # "brownies" becomes "brownie", so plurals still match
    words = [w.lower().removesuffix("s") for w in keywords or []]
    # diet and meal words aren't dish names; diet and allergies are filtered anyway
    ignore = {"jain", "veg", "vegetarian", "nonveg", "gluten", "gluten free",
              "gluten-free", "lunch", "dinner", "light", "food", "meal", "spicy"}
    words = [w for w in words if w not in ignore]
    sweets = ["jamun", "rasmalai", "brownie", "custard", "chikki"]
    if set(words) & {"sweet", "dessert", *sweets}:
        min_spice = 0
    if {"sweet", "dessert"} & set(words):
        words = sweets
    patterns = [f"%{w.replace(' ', '%')}%" for w in words] or ["%"]
    with get_connection() as conn:
        rows = conn.cursor(row_factory=dict_row).execute(
            """SELECT d.*, r.name AS restaurant, r.lat, r.lng
               FROM dishes d JOIN restaurants r ON r.id = d.restaurant_id
               WHERE r.is_open AND r.city = %(city)s
                 AND d.name ILIKE ANY(%(patterns)s)
                 AND d.spice_level >= %(min_spice)s
                 AND (%(max_price)s::int IS NULL OR d.price <= %(max_price)s::int)
               ORDER BY d.rating DESC""",
            {"city": user["city"], "patterns": patterns,
             "min_spice": min_spice, "max_price": max_price}).fetchall()
    safe = []
    for d in rows:
        if why_blocked(d, user):   # safety guardrail
            continue
        km = distance_km(user["lat"], user["lng"], d.pop("lat"), d.pop("lng"))
        d["eta_minutes"] = round(d["prep_minutes"] + km / 20 * 60)
        # apply the time limit BEFORE keeping only the top 8
        if max_eta is None or d["eta_minutes"] <= max_eta:
            safe.append(d)
    return safe[:8]

# the cart's items and total price
def view_cart(user):
    with get_connection() as conn:
        items = conn.cursor(row_factory=dict_row).execute(
            """SELECT d.id AS dish_id, d.name, d.price, c.quantity,
                      d.restaurant_id, r.name AS restaurant
               FROM cart_items c
               JOIN dishes d ON d.id = c.dish_id
               JOIN restaurants r ON r.id = d.restaurant_id
               WHERE c.user_id = %s ORDER BY d.id""", (user["id"],)).fetchall()
    # add up price x quantity
    return {"items": items, "total": sum(i["price"] * i["quantity"] for i in items)}

# a positive quantity adds, a negative one removes
def add_to_cart(user, dish_id, quantity):
    with get_connection() as conn:
        # fetch the dish along with its restaurant's open flag
        dish = conn.cursor(row_factory=dict_row).execute(
            """SELECT d.*, r.is_open FROM dishes d
               JOIN restaurants r ON r.id = d.restaurant_id
               WHERE d.id = %s""", (dish_id,)).fetchone()
        if not dish:
            raise HTTPException(404, "Dish not found")
        if quantity > 0:
            if not dish["is_open"]:
                raise HTTPException(400, "Restaurant is closed")
            reason = why_blocked(dish, user)
            if reason:
                raise HTTPException(400, reason)
            # is anything from a different restaurant already in the cart?
            other = conn.execute(
                """SELECT 1 FROM cart_items c JOIN dishes d ON d.id = c.dish_id
                   WHERE c.user_id = %s AND d.restaurant_id <> %s""",
                (user["id"], dish["restaurant_id"])).fetchone()
            if other:
                raise HTTPException(400, "Cart has another restaurant's dishes. Remove them first.")
        # insert the dish, or change its quantity if it's already there
        conn.execute(
            """INSERT INTO cart_items VALUES (%s, %s, %s)
               ON CONFLICT (user_id, dish_id)
               DO UPDATE SET quantity = cart_items.quantity + EXCLUDED.quantity""",
            (user["id"], dish_id, quantity))
        # drop anything that reached zero
        conn.execute("DELETE FROM cart_items WHERE quantity <= 0")
    return view_cart(user)

if __name__ == "__main__":
    with get_connection() as conn:
        conn.execute(TABLES)
    print("Cart table ready")