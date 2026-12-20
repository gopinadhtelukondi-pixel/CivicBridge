#Contains the backend welcome and health-check APIs.
from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/")
def home():
    return {
        "message": "Welcome to CivicBridge",
        "status": "Backend is running"
    }


@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "project": "CivicBridge"
    }
