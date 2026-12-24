# Literal limits a value to fixed choices
from typing import Literal
# Query lets a parameter be repeated, giving a list
from fastapi import FastAPI, Query
from search import search_restaurants

app = FastAPI()

# health check
@app.get("/health")
def health():
    return {"status": "ok"}

# parameters with no default are required
@app.get("/restaurants")
def restaurants(city: str, lat: float, lng: float,
                diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "nonveg",
                exclude: list[str] = Query(default=[]), cuisine: str | None = None,
                min_rating: float | None = None, max_price: int | None = None,
                max_eta: int | None = None):
    return search_restaurants(city, lat, lng, diet, exclude, cuisine,
                              min_rating, max_price, max_eta)