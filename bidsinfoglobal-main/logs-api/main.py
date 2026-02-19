from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.logs import logs_router
from api.scripts import scripts_router

app = FastAPI()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For dev, restrict in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Routers
app.include_router(logs_router)
app.include_router(scripts_router) 