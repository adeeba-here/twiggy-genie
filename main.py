# bring in FastAPI, the tool that builds the API
from fastapi import FastAPI

# create the application; everything else gets attached to it
app = FastAPI()

# when someone visits "/health", run the function below
@app.get("/health")
def health():
    # send back a small JSON reply to show the app is alive
    return {"status": "ok"}