"""Aggregate every v1 router under one prefix."""

from fastapi import APIRouter

from app.api.v1 import chat, health

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(chat.router)
