"""Dedicated Uvicorn entry point; offline evaluation imports remain untouched."""
from production_gemini import install_production_gemini

install_production_gemini()

from main import app
