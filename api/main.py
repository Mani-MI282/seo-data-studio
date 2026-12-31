"""SEO Data Studio API — FastAPI core next to Streamlit UI."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import services.db as db
from api.routes import health, projects, snapshots, tasks


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init()
    yield

app = FastAPI(
    title="SEO Data Studio API",
    version="0.1.0",
    description="Read/write core project data. Streamlit remains the primary UI for now.",
    lifespan=lifespan,
)

# Only the local UI/docs origins may call the API from a browser. Credentials are
# not allowed: the API has no auth, so a wildcard origin would let any site read
# or write project data from the user's browser. Override with a comma-separated
# SEO_STUDIO_CORS_ORIGINS if needed.
_DEFAULT_CORS = "http://localhost:8502,http://127.0.0.1:8502,http://localhost:8000,http://127.0.0.1:8000"
_CORS_ORIGINS = [
    o.strip() for o in os.environ.get("SEO_STUDIO_CORS_ORIGINS", _DEFAULT_CORS).split(",") if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(health.router)
app.include_router(projects.router)
app.include_router(snapshots.router)
app.include_router(tasks.router)

@app.get("/")
def root():
    return {
        "name": "SEO Data Studio API",
        "docs": "/docs",
        "health": "/health",
    }
