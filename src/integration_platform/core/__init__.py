"""Shared infrastructure for all modules: settings, error format, authentication.

Public interface of this module: only names listed in __all__ may be used by other modules.
"""

from integration_platform.core.config import Settings, get_settings
from integration_platform.core.errors import (
    AppError,
    ErrorResponse,
    NotFoundError,
    register_error_handlers,
)
from integration_platform.core.security import (
    CurrentUser,
    User,
    auth_router,
    create_access_token,
    get_current_user,
)

__all__ = [
    "AppError",
    "CurrentUser",
    "ErrorResponse",
    "NotFoundError",
    "Settings",
    "User",
    "auth_router",
    "create_access_token",
    "get_current_user",
    "get_settings",
    "register_error_handlers",
]
