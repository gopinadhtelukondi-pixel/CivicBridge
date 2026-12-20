#Acts as the main entry point. It connects all the route files and starts the FastAPI application.

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.models.department import Department
from app.models.user import User
from app.models.document import Document
from app.routes import ask, health, documents
from app.models.conversation import Conversation, ChatMessage
from app.routes.conversations import router as conversations_router
from app.routes.auth import router as auth_router
from app.routes.admin import router as admin_router
from app.routes.departments import admin_router as departments_admin_router, officer_router

# Apply database changes with `alembic upgrade head` before starting the API.


# Create FastAPI application
app = FastAPI(
    title="CivicBridge API",
    description="AI-powered Citizen Assistance Platform",
    version="1.0.0"
)


# CORS configuration can be overridden for local or hosted frontends.
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Connect all routes
app.include_router(health.router)
app.include_router(ask.router)
app.include_router(documents.router)
app.include_router(auth_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(departments_admin_router)
app.include_router(officer_router)
app.include_router(
    conversations_router,
    prefix="/api",
    tags=["Conversations"]
)
