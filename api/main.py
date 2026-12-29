"""SEO Data Studio API — FastAPI core next to Streamlit UI."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import health, projects, snapshots, tasks
import services.db as db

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
