"""Documents API: read documents and their statuses. Built in steps 2 and 6.

Public interface of this module: only names listed in __all__ may be used by other modules.
"""

from integration_platform.documents.router import router

__all__ = ["router"]
