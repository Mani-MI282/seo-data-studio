FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DEFAULT_TIMEOUT=300 \
    PIP_RETRIES=10

WORKDIR /app

# System deps for lxml (optional but helps)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libxml2-dev libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

# Only the lean runtime set by default. Pass --build-arg INSTALL_OPTIONAL=1 for redis/structlog/duckdb.
ARG INSTALL_OPTIONAL=0
COPY requirements.txt requirements-optional.txt ./
RUN pip install --retries 10 --timeout 300 -r requirements.txt \
    && if [ "$INSTALL_OPTIONAL" = "1" ]; then pip install --retries 10 --timeout 300 -r requirements-optional.txt; fi \
    && python -c "import bs4, requests, lxml, streamlit, fastapi; print('deps-ok')"

# Unprivileged runtime user. The entrypoint starts as root only to fix the data volume
# ownership, then drops to this user (see docker-entrypoint.sh).
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin app \
    && mkdir -p /app/data && chown app:app /app/data

COPY . .
RUN chmod 755 /app/docker-entrypoint.sh

EXPOSE 8502 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["streamlit","run","app.py","--server.address=0.0.0.0","--server.port=8502","--server.enableCORS=false","--server.enableXsrfProtection=false"]
