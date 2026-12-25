import os
from dotenv import load_dotenv
from google import genai
# the error type Gemini raises
from google.genai import errors

load_dotenv()
client = genai.Client()

# split the comma-separated text into a list
MODELS = os.environ.get("GEMINI_MODELS", "gemini-3.5-flash-lite").split(",")

# try each model in order until one answers
async def generate(contents, config=None):
    last_error = None
    for model in MODELS:
        try:
            # "aio" is the async client, so the server isn't blocked while waiting
            return await client.aio.models.generate_content(
                model=model.strip(), contents=contents, config=config)
        except errors.APIError as error:
            # 404 = model gone, 429 = limit reached, 500/503 = Google is busy
            if error.code not in (404, 429, 500, 503):
                raise  # other errors, like a wrong key, should be seen
            last_error = error
    # every model failed
    raise last_error

# quick test: "python llm.py"
if __name__ == "__main__":
    import asyncio
    print(asyncio.run(generate("Reply with exactly: fallback works")).text)