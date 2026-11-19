"""ContextOS Agent Communication Protocol (CACP 1.0) Module."""

from .protocol import CACPMessage
from .integrity import IntegrityVerifier

__all__ = ["CACPMessage", "IntegrityVerifier"]
