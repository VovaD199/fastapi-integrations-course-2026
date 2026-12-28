"""Ingestion pipeline: validate, normalize, quarantine and save documents. Built in steps 3 and 8.

Public interface of this module: only names listed in __all__ may be used by other modules.
"""

from integration_platform.ingestion.router import router

__all__ = ["router"]
