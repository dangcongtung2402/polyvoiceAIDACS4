#!/bin/sh
set -eu

echo "Waiting for PostgreSQL..."
attempt=0
until python -c "from sqlalchemy import text; from app.db.session import engine; connection = engine.connect(); connection.execute(text('SELECT 1')); connection.close()" 2>/dev/null; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 30 ]; then
        echo "PostgreSQL did not become ready in time." >&2
        exit 1
    fi
    sleep 2
done

echo "PostgreSQL is ready. Applying Alembic migrations..."
alembic upgrade head

echo "Starting PolyVoice API..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
