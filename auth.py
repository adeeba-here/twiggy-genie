# hashlib scrambles text, hmac compares safely, secrets makes random values
import hashlib, hmac, secrets
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from db import get_connection

# centre of each city, used when no exact location is given
CITIES = {"Bengaluru": (12.9716, 77.5946), "Mumbai": (19.0760, 72.8777),
          "Delhi": (28.6139, 77.2090), "Hyderabad": (17.3850, 78.4867),
          "Chennai": (13.0827, 80.2707), "Pune": (18.5204, 73.8567)}

TABLES = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,          -- SERIAL numbers users automatically
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    address TEXT NOT NULL,
    city TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    diet TEXT NOT NULL,
    allergens TEXT[] NOT NULL,
    budget INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tokens (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""

# scramble a password; the random "salt" makes equal passwords look different
def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), n=2**14, r=8, p=1)
    return salt + ":" + digest.hex()

# we store only the token's hash, so a leaked database reveals no usable tokens
def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()

# make a new token for a user
def new_token(conn, user_id):
    token = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO tokens (token_hash, user_id) VALUES (%s, %s)",
                 (hash_token(token), user_id))
    return token

def create_user(email, password, address, city, diet, allergens, budget):
    lat, lng = CITIES[city]
    try:
        with get_connection() as conn:
            user_id = conn.execute(
                """INSERT INTO users (email, password_hash, address, city, lat, lng,
                   diet, allergens, budget)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (email.lower(), hash_password(password), address, city, lat, lng,
                 diet, allergens, budget)).fetchone()[0]
            return new_token(conn, user_id)
    except UniqueViolation:
        raise HTTPException(409, "Email already registered")

def login(email, password):
    with get_connection() as conn:
        row = conn.execute("SELECT id, password_hash FROM users WHERE email = %s",
                           (email.lower(),)).fetchone()
        # hash the typed password with the same salt and compare
        if row and hmac.compare_digest(hash_password(password, row[1].split(":")[0]), row[1]):
            return new_token(conn, row[0])
    raise HTTPException(401, "Wrong email or password")

# find who owns a token; tokens expire after 60 days
def user_from_token(token):
    with get_connection() as conn:
        return conn.cursor(row_factory=dict_row).execute(
            """SELECT u.id, u.email, u.address, u.city, u.lat, u.lng, u.diet,
                      u.allergens, u.budget
               FROM users u JOIN tokens t ON t.user_id = u.id
               WHERE t.token_hash = %s AND t.created_at > now() - interval '60 days'""",
            (hash_token(token),)).fetchone()

# reads the "Authorization: Bearer <token>" header
bearer = HTTPBearer()

def current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    user = user_from_token(credentials.credentials)
    if not user:
        raise HTTPException(401, "Invalid or expired token")
    return user

# running "python auth.py" creates the two tables
if __name__ == "__main__":
    with get_connection() as conn:
        conn.execute(TABLES)
    print("User tables ready")