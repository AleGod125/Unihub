# UniHub API image. The same image runs in development (code mounted, Flask
# reloader) and production (gunicorn); docker compose chooses the command.
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# postgresql-client provides pg_isready / pg_dump for the entrypoint and backups.
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-dev.txt ./
ARG INSTALL_DEV=false
RUN if [ "$INSTALL_DEV" = "true" ]; then pip install -r requirements-dev.txt; else pip install -r requirements.txt; fi

COPY . .

# /data/uploads is the private file store in production (a named volume keeps this ownership).
RUN useradd --create-home --uid 1000 unihub && mkdir -p /data/uploads && chown -R unihub:unihub /app /data
USER unihub

ENV FLASK_APP=wsgi.py
EXPOSE 5000

ENTRYPOINT ["./docker/entrypoint.sh"]
# One process with threads: the video-room registry lives in memory and every call socket holds a thread.
# shortcut: single process, so rooms are not shared across hosts; scale out only with a shared bus (Redis) or an SFU.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--worker-class", "gthread", "--threads", "100", "--access-logfile", "-", "wsgi:app"]
