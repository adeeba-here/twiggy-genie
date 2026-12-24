# lets us read settings from the computer
import os
# the Postgres library
import psycopg
# reads the .env file
from dotenv import load_dotenv

# load the lines in .env as settings
load_dotenv()

# open a connection to Neon, using the secret string
def get_connection():
    return psycopg.connect(os.environ["DATABASE_URL"])

# this part runs only when you run this file directly
if __name__ == "__main__":
    # "with" closes the connection automatically afterwards
    with get_connection() as conn:
        # ask the database a tiny question to check it answers
        row = conn.execute("SELECT version()").fetchone()
        print(row[0])