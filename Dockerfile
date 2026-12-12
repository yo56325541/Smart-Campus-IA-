# Dockerfile de production pour l'API SmartCampus AI
FROM python:3.12-slim

# Configuration des variables d'environnement Python
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Installation des dépendances système nécessaires
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copie et installation des dépendances Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Code de l'API, migrations, données de démonstration (db/seed.py, importé par l'API) et corpus RAG officiel
COPY app/ ./app/
COPY alembic/ ./alembic/
COPY alembic.ini .
COPY db/ ./db/
COPY data/ ./data/
COPY scripts/ ./scripts/
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

# Utilisateur non-root ; storage/ (fichiers déposés) est monté sur un volume nommé
RUN useradd -m -u 1000 appuser \
    && mkdir -p /app/storage \
    && sed -i 's/\r$//' /usr/local/bin/docker-entrypoint.sh \
    && chmod +x /usr/local/bin/docker-entrypoint.sh \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Vérification de santé intégrée (Readiness probe)
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health/live || exit 1

# Migrations Alembic au démarrage, puis l'API (WEB_CONCURRENCY workers)
ENTRYPOINT ["docker-entrypoint.sh"]
