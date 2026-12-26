from psycopg.rows import dict_row
from db import get_connection
import cart

# type the email you use to log in
email = input("Email: ").strip().lower()

# fetch that user's saved profile
with get_connection() as conn:
    user = conn.cursor(row_factory=dict_row).execute(
        "SELECT * FROM users WHERE email = %s", (email,)).fetchone()

# show the filters applied to every search
print(user["city"], user["diet"], user["allergens"])

# run the same search Genie ran: no keywords, spice 3+, up to Rs 500
found = cart.search_dishes(user, [], 3, 500)
print(len(found), "dishes found")
for d in found[:3]:
    print(d["name"], d["price"], d["restaurant"])

# what is already in the cart?
print(cart.view_cart(user))