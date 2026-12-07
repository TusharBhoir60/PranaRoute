"""API v1 routes."""

from app.api.v1 import auth, incidents, ranking, requests, holds, hospitals, events, simulation

__all__ = [
    "auth",
    "incidents",
    "ranking",
    "requests",
    "holds",
    "hospitals",
    "events",
    "simulation",
]