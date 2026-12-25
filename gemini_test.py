# read settings such as the key
import os
from dotenv import load_dotenv
# Google's library for Gemini
from google import genai

# load the .env file
load_dotenv()

# the client finds GEMINI_API_KEY by itself
client = genai.Client()

# send one message to the model
response = client.models.generate_content(
    model=os.environ["GEMINI_MODEL"],
    contents="Reply with exactly: Genie is ready",
)

# print the model's answer
print(response.text)