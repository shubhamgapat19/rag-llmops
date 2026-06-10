FROM python:3.11-slim

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy source
COPY . .

# Install package (resolves all deps)
RUN pip install --no-cache-dir .

# Ensure volume-mounted source takes priority over site-packages
ENV PYTHONPATH=/app

# Run migrations then start server
CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000"]

EXPOSE 8000