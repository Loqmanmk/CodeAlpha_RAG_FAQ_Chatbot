"""Dependency wiring (composition root for the HTTP layer).

Routers ask for abstractions here; concrete classes are chosen in one place,
which keeps the services unaware of FastAPI (Dependency Inversion).
"""

from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings


def get_app_settings(request: Request) -> Settings:
    """Return the settings the running app was built with."""
    settings: Settings = request.app.state.settings
    return settings


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
