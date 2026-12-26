FROM python:3.12-slim
WORKDIR /app

# system deps for lxml (optional but helps)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libxml2-dev libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -c "import bs4, requests, lxml; print('deps-ok', bs4.__version__)"

COPY . .
EXPOSE 8502
CMD ["streamlit","run","app.py","--server.address=0.0.0.0","--server.port=8502","--server.enableCORS=false","--server.enableXsrfProtection=false"]
