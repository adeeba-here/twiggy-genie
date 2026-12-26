from contextlib import asynccontextmanager
from mcp_server import mcp, mcp_app
from typing import Annotated
from pydantic import BeforeValidator
from allergens import clean_allergens
import agent
from fastapi.responses import FileResponse, JSONResponse
import secrets
from typing import Literal
from fastapi import FastAPI, Depends
# BaseModel describes and checks the data a request must contain
from pydantic import BaseModel, Field
import auth
import cart
import orders
from search import search_restaurants
from google.genai import errors

# start the MCP server when the app starts, stop it when the app stops
@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield

app = FastAPI(lifespan=lifespan)

# if every Gemini model fails, reply politely instead of crashing
@app.exception_handler(errors.APIError)
def model_busy(request, error):
    return JSONResponse(status_code=503, content={
        "detail": "Genie is busy right now. Please try again in a minute."})

# only these values are accepted
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
City = Literal["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]
Allergen = Literal["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"]

class Profile(BaseModel):
    diet: Diet
        # clean the words first, then check they're allowed
    allergens: Annotated[list[Allergen], BeforeValidator(clean_allergens)] = []
    city: City
    budget: int = Field(default=500, gt=0)  # gt=0 means greater than zero

# signup needs everything in Profile, plus these
class Signup(Profile):
    email: str
    password: str = Field(min_length=8)
    address: str

class Login(BaseModel):
    email: str
    password: str

@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return {"status": "ok"}

@app.post("/api/signup")
def signup(data: Signup):
    return {"token": auth.create_user(**data.model_dump())}

@app.post("/api/login")
def login(data: Login):
    return {"token": auth.login(data.email, data.password)}

# required by the judges: a fresh test user each time
@app.post("/api/eval/token")
def eval_token(data: Profile):
    email = f"eval-{secrets.token_hex(8)}@test.local"
    return {"token": auth.create_user(email, secrets.token_urlsafe(16),
                                      "Test address", **data.model_dump())}

# show the logged-in user's profile
@app.get("/me")
def me(user=Depends(auth.current_user)):
    return user

# diet, allergens and location now come from the profile, not the URL
@app.get("/restaurants")
def restaurants(cuisine: str | None = None, min_rating: float | None = None,
                max_price: int | None = None, max_eta: int | None = None,
                user=Depends(auth.current_user)):
    return search_restaurants(user["city"], user["lat"], user["lng"], user["diet"],user["allergens"], cuisine, min_rating, max_price, max_eta)

# what the request to change a cart must contain
class CartItem(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=-50, le=50)  # between -50 and 50

@app.get("/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, user=Depends(auth.current_user)):
    return cart.get_menu(restaurant_id, user)

@app.get("/cart")
def show_cart(user=Depends(auth.current_user)):
    return cart.view_cart(user)

@app.post("/cart")
def change_cart(item: CartItem, user=Depends(auth.current_user)):
    return cart.add_to_cart(user, item.dish_id, item.quantity)
class PlaceOrder(BaseModel):
    confirmation_id: str
    confirm_above_2000: bool = False

@app.post("/orders/preview")
def preview(user=Depends(auth.current_user)):
    return orders.preview_order(user)

@app.post("/orders")
def place(data: PlaceOrder, user=Depends(auth.current_user)):
    return orders.place_order(user, data.confirmation_id, data.confirm_above_2000)

@app.get("/orders/{order_id}")
def track(order_id: int, user=Depends(auth.current_user)):
    return orders.track_order(user, order_id)

@app.post("/orders/{order_id}/cancel")
def cancel(order_id: int, user=Depends(auth.current_user)):
    return orders.cancel_order(user, order_id)

class ChatMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1000)

@app.post("/api/chat")
async def chat(data: ChatMessage, user=Depends(auth.current_user),credentials=Depends(auth.bearer)):
    return await agent.chat(user, credentials.credentials, data.message)

# show the chat page at the home address
@app.get("/")
def home():
    return FileResponse("index.html")
# must be last, so your other routes are matched first
app.mount("/", mcp_app)