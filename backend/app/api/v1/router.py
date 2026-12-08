"""Aggregate every v1 router under one prefix."""

from fastapi import APIRouter

from app.api.v1 import auth, chat, faqs, feedback, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(chat.router)
api_router.include_router(faqs.router)
api_router.include_router(auth.router)
api_router.include_router(feedback.router)
