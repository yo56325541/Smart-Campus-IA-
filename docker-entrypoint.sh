#!/bin/sh
# Démarrage du conteneur API : schéma de base à jour (Alembic), puis Uvicorn.
set -e
echo "[entrypoint] Migrations Alembic (alembic upgrade head)…"
alembic upgrade head
echo "[entrypoint] Démarrage de l'API sur le port 8000 (${WEB_CONCURRENCY:-2} worker(s))"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers "${WEB_CONCURRENCY:-2}"
