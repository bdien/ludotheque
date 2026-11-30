#!/usr/bin/env sh

nginx
cd /app/src/api && uv run --no-sync --no-dev uvicorn main:app --root-path /api --uds /tmp/uvicorn.sock
