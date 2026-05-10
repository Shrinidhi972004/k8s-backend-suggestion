from fastapi import APIRouter
from app.config import settings

router = APIRouter()


@router.get("/health", summary="Health check")
def health():
    return {"status": "ok", "version": settings.VERSION, "app": settings.APP_NAME}