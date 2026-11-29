"""Vercel entry point: the FastAPI app from backend/ serves /api/*. Static files come from frontend/."""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'backend'))
os.environ.setdefault('GLSEARCH_FRONTEND', '/nonexistent')  # the CDN serves frontend/, not the function

from app import app  # noqa: E402,F401
