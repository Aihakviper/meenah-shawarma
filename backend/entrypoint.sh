#!/bin/sh
set -e

echo "Running Alembic database migrations..."
alembic upgrade head

echo "Starting Meenah Shawarma FastAPI server..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers "${WEB_CONCURRENCY:-2}"
