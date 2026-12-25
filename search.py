# maths functions for distance
import math
# makes each database row come back as a dictionary
from psycopg.rows import dict_row
# your database connection
from db import get_connection

# which dish types each diet may eat
DIETS = {"veg": ["veg"], "jain": ["veg"],
         "eggetarian": ["veg", "egg"], "nonveg": ["veg", "egg", "nonveg"]}

# straight-line distance in km between two map points (haversine formula)
def distance_km(lat1, lng1, lat2, lng2):
    lat1, lng1, lat2, lng2 = map(math.radians, [lat1, lng1, lat2, lng2])
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(a))  # 6371 = Earth's radius in km

# join restaurants to their dishes, keep matching dishes, one row per restaurant
QUERY = """
SELECT r.id, r.name, r.cuisine, r.rating, r.lat, r.lng,
       MIN(d.price) AS cheapest_dish, MIN(d.prep_minutes) AS prep_minutes
FROM restaurants r
JOIN dishes d ON d.restaurant_id = r.id
WHERE r.is_open                      -- never show closed restaurants
  AND r.city = %(city)s
  AND (%(cuisine)s::text IS NULL OR r.cuisine ILIKE %(cuisine)s)  -- ignores capitals
  AND (%(min_rating)s::real IS NULL OR r.rating >= %(min_rating)s::real)
  AND (%(max_price)s::int IS NULL OR d.price <= %(max_price)s::int)
  AND d.veg_type = ANY(%(veg_types)s)
  AND (NOT %(jain)s OR d.jain_friendly)
  AND NOT (d.allergens && %(exclude)s::text[])  -- && means "shares any item"
  AND (%(name)s::text IS NULL OR r.name ILIKE '%%' || %(name)s || '%%')
GROUP BY r.id
"""

def search_restaurants(city, lat, lng, diet="nonveg", exclude=None, cuisine=None,
                       min_rating=None, max_price=None, max_eta=None, name=None):
    # values are sent separately from the SQL, which blocks SQL injection
    values = {"city": city, "cuisine": cuisine, "min_rating": min_rating,
              "max_price": max_price, "veg_types": DIETS[diet],
              "jain": diet == "jain", "exclude": exclude or [], "name": name}
    with get_connection() as conn:
        rows = conn.cursor(row_factory=dict_row).execute(QUERY, values).fetchall()

    results = []
    for row in rows:
        km = distance_km(lat, lng, row.pop("lat"), row.pop("lng"))
        # delivery time = cooking + travel, assuming 20 km per hour
        row["eta_minutes"] = round(row.pop("prep_minutes") + km / 20 * 60)
        if max_eta is None or row["eta_minutes"] <= max_eta:
            results.append(row)
    # best rated first, top 10 only
    return sorted(results, key=lambda r: r["rating"], reverse=True)[:10]