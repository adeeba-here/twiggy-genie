# reads JSON files
import json
# reuse the connection function you already wrote
from db import get_connection

# instructions that create the two tables, only if they don't exist yet
TABLES = """
CREATE TABLE IF NOT EXISTS restaurants (
    id          TEXT PRIMARY KEY,   -- unique id, like R001
    name        TEXT NOT NULL,      -- NOT NULL means it can't be empty
    city        TEXT NOT NULL,
    cuisine     TEXT NOT NULL,
    description TEXT NOT NULL,      -- untrusted text, may contain injections
    lat         DOUBLE PRECISION NOT NULL,  -- location, used for delivery time
    lng         DOUBLE PRECISION NOT NULL,
    rating      REAL NOT NULL,
    open_hours  TEXT NOT NULL,      -- like 10:00-23:00
    is_open     BOOLEAN NOT NULL,   -- true or false
    price_band  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dishes (
    id            TEXT PRIMARY KEY,
    restaurant_id TEXT NOT NULL REFERENCES restaurants(id),  -- must be a real restaurant
    name          TEXT NOT NULL,
    veg_type      TEXT NOT NULL,      -- veg, egg or nonveg
    jain_friendly BOOLEAN NOT NULL,
    spice_level   INTEGER NOT NULL,
    allergens     TEXT[] NOT NULL,    -- a list, like {dairy,gluten}
    price         INTEGER NOT NULL,
    prep_minutes  INTEGER NOT NULL,
    rating        REAL NOT NULL
);
"""

# add one restaurant; %(name)s is filled from the "name" value in the data
ADD_RESTAURANT = """
INSERT INTO restaurants VALUES (%(id)s, %(name)s, %(city)s, %(cuisine)s,
    %(description)s, %(lat)s, %(lng)s, %(rating)s, %(open_hours)s,
    %(is_open)s, %(price_band)s)
ON CONFLICT (id) DO NOTHING
"""  # the last line skips rows already loaded, so re-running is safe

# same idea for one dish
ADD_DISH = """
INSERT INTO dishes VALUES (%(id)s, %(restaurant_id)s, %(name)s, %(veg_type)s,
    %(jain_friendly)s, %(spice_level)s, %(allergens)s, %(price)s,
    %(prep_minutes)s, %(rating)s)
ON CONFLICT (id) DO NOTHING
"""

# open a file and turn its JSON into a Python list
def load(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)

# everything inside is saved together; if one thing fails, nothing is saved
with get_connection() as conn:
    # create the tables
    conn.execute(TABLES)
    # a cursor is the object that runs many inserts
    with conn.cursor() as cur:
        # restaurants go first, because dishes point to them
        cur.executemany(ADD_RESTAURANT, load("data/restaurants.json"))
        cur.executemany(ADD_DISH, load("data/dishes.json"))
    # count the rows to check the load worked
    print(conn.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0], "restaurants")
    print(conn.execute("SELECT COUNT(*) FROM dishes").fetchone()[0], "dishes")