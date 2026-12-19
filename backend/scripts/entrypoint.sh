#!/bin/sh
set -e
echo "A aplicar migrações..."
alembic upgrade head
exec "$@"
