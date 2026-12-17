"""
Entry point for Advanced Text Segment Analysis.

Usage:
    python run.py

This starts a Uvicorn dev server with autoreload at http://127.0.0.1:8000
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
