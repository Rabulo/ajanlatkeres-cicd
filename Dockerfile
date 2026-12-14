# 1. lépcső: a függőségek telepítése külön virtuális környezetbe.
FROM python:3.11-slim-bookworm AS builder
WORKDIR /build
RUN python -m venv /opt/venv
COPY requirements.txt .
RUN /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# 2. lépcső: a végleges image csak a kész környezetet és az alkalmazást kapja meg.
FROM python:3.11-slim-bookworm

# Az alkalmazás nem rootként fut, és csak a /data mappába írhat.
RUN useradd --system --no-create-home app && mkdir /data && chown app /data

WORKDIR /srv
COPY --from=builder /opt/venv /opt/venv
COPY app ./app

# A build a commit rövid azonosítóját adja át, ezt mutatja a /health és a weboldal alja.
ARG APP_VERSION=dev
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DATABASE_PATH=/data/ajanlatkeresek.db \
    APP_VERSION=$APP_VERSION

USER app
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
