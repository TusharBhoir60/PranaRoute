"""API v1 routes."""

from app.api.v1 import auth, events, holds, hospitals, incidents, ranking, requests, simulation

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
