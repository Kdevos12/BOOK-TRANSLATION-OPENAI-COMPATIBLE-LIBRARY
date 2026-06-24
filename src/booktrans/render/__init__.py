"""Pluggable rendering strategies (Strategy pattern)."""

from .base import Renderer
from .overlay import OverlayRenderer
from .reflow import ReflowRenderer

__all__ = ["Renderer", "OverlayRenderer", "ReflowRenderer"]
