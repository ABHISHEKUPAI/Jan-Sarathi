#!/usr/bin/env sh
set -eu

python -m app.db.bootstrap --wait-only
alembic -c /app/alembic.ini upgrade head
python -m app.db.bootstrap

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
