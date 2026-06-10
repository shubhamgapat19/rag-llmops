"""Entry point — run with: uvicorn main:app --reload

This file exists so you can run:
  cd backend
  uvicorn main:app --reload --host 0.0.0.0 --port 8000

Or in production:
  uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
"""

from src.app import app  # noqa: F401

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
