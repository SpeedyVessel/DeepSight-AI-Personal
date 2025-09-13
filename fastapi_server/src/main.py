from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# Enable CORS for local dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For dev only, restrict in production
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/hello")
async def hello():
    print("hello world")  # Prints to server console
    return {"message": "Printed to backend"}
