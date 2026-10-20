# syntax=docker/dockerfile:1.7
# =============================================================================
# Multi-stage build.
#
# One image serves the API, the workers and Beat — they differ only by command.
# That guarantees all three run identical code, which matters because a
# connector fix must reach the worker and the API's registry endpoint at the
# same moment.
#
# The Playwright browser lives in a separate final stage so a deployment that
# runs no dynamic connector is not forced to ship ~400 MB of Chromium.
# =============================================================================

ARG PYTHON_VERSION=3.11-slim-bookworm

# -----------------------------------------------------------------------------
FROM python:${PYTHON_VERSION} AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

# Les dépôts Debian en HTTPS plutôt qu'en HTTP.
#
# Ce n'est pas une préférence de durcissement, c'est une correction de
# portabilité. Mesuré depuis un conteneur, sur un réseau qui refuse le port 80
# sortant :
#
#     http://deb.debian.org/debian/dists/bookworm/InRelease  -> Connection refused
#     https://deb.debian.org/debian/dists/bookworm/InRelease -> 200
#
# Là-bas, chaque `apt-get update` échouait et `apt-get install` répondait
# « Unable to locate package » pour la TOTALITÉ des paquets — ce qui se lit
# comme un Dockerfile cassé alors que la liste de paquets est simplement vide.
# Le symptôme ne désigne jamais sa cause, d'où ce commentaire.
#
# apt parle HTTPS nativement depuis la 1.5 et bookworm embarque la 2.6 : aucun
# paquet supplémentaire n'est requis, et là où le port 80 fonctionne ceci ne
# coûte rien. Les deux emplacements sont traités parce que l'image peut porter
# l'ancien `sources.list` ou le `debian.sources` au format deb822.
RUN sed -i 's|http://|https://|g' /etc/apt/sources.list.d/debian.sources 2>/dev/null || true; \
    sed -i 's|http://|https://|g' /etc/apt/sources.list 2>/dev/null || true; \
    apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        libxml2-dev \
        libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY pyproject.toml README.md ./

# Dependencies first, resolved against a STUB package.
#
# `pip install .` needs *a* package on disk, not the real one: setuptools is
# told `include = ["app*"]`, and an empty `app/__init__.py` satisfies it while
# the 61 dependencies are resolved and downloaded. The real source arrives in
# the layer below, where `--no-deps` installs the project alone.
#
# This ordering is the whole point. With `COPY app ./app` above this line —
# which is how it was written — editing a single Python file invalidated the
# install layer and, with `PIP_NO_CACHE_DIR=1`, re-downloaded every dependency.
# Measured on the network this was built on (~140 kB/s), that turned a one-line
# backend change into a ten-minute rebuild of two images. Dependencies change
# when `pyproject.toml` changes; application code changes constantly. They do
# not belong in the same layer.
RUN mkdir -p app && touch app/__init__.py

# Build a self-contained virtualenv that the runtime stage copies wholesale.
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --upgrade pip setuptools wheel && pip install .

# The real source. `--force-reinstall` because the stub was installed under the
# same name and version, and `--no-deps` because the tree above is already
# resolved — without it pip would revisit all 61 and undo the split.
COPY app ./app
RUN pip install --no-deps --force-reinstall .

# -----------------------------------------------------------------------------
FROM python:${PYTHON_VERSION} AS runtime-base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    SMARTTENDER_CONFIG_DIR=/app/config

# Runtime libraries only — no compilers in the shipped image.
#
# Tesseract with the French and English language packs powers the OCR fallback
# for scanned tender documents; libgl1/libglib are OpenCV's runtime
# dependencies for the pre-OCR image cleanup. Together they are the difference
# between reading a scanned cahier des charges and scoring it on its title.
# HTTPS pour les dépôts, même raison qu'à l'étage `builder` plus haut.
RUN sed -i 's|http://|https://|g' /etc/apt/sources.list.d/debian.sources 2>/dev/null || true; \
    sed -i 's|http://|https://|g' /etc/apt/sources.list 2>/dev/null || true; \
    apt-get update && apt-get install -y --no-install-recommends \
        libpq5 \
        libxml2 \
        libxslt1.1 \
        tesseract-ocr \
        tesseract-ocr-fra \
        tesseract-ocr-eng \
        # Arabic: Tunisian and Moroccan notices carry an Arabic header beside
        # the French body, and scanned ones are sometimes Arabic throughout.
        # Without the pack Tesseract reads those glyphs as Latin and produces
        # confident nonsense — measured on a real upload, the French came out
        # 99.9% legible while the Arabic header became "jloill camigill plan".
        tesseract-ocr-ara \
        libgl1 \
        libglib2.0-0 \
        curl \
        tini \
    && rm -rf /var/lib/apt/lists/*

# Never run as root.
RUN groupadd --system --gid 1001 smarttender \
    && useradd --system --uid 1001 --gid smarttender --create-home smarttender

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app

# -----------------------------------------------------------------------------
# Chromium, for deployments that run a `strategy: dynamic` connector.
#
# THIS STAGE DERIVES FROM `runtime-base`, NOT FROM `runtime`, AND THAT IS THE
# WHOLE POINT. It used to be `FROM runtime`, which placed it after the
# application COPY — so editing a single Python file invalidated it and
# re-downloaded Chromium, about 150 MB. Measured on the network this was built
# on (~140 kB/s): 1212 seconds for a one-line change. Chromium depends on
# system libraries and on nothing we write, so it belongs before our code.
FROM runtime-base AS browser-base

USER root
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright
RUN pip install playwright \
    && playwright install --with-deps chromium \
    && chmod -R a+rX /opt/playwright

# -----------------------------------------------------------------------------
# The two shipped images. Their tails are identical by necessity: a Dockerfile
# stage has one parent, so the application layers cannot be shared between a
# base that carries Chromium and one that does not. KEEP THE TWO BLOCKS BELOW
# IN SYNC — the alternative was putting Chromium's system libraries into the
# API image too, which is a permanent cost to avoid a duplication.
FROM runtime-base AS runtime

COPY --chown=smarttender:smarttender app ./app
COPY --chown=smarttender:smarttender config ./config
COPY --chown=smarttender:smarttender alembic ./alembic
COPY --chown=smarttender:smarttender alembic.ini pyproject.toml ./
COPY --chown=smarttender:smarttender scripts ./scripts

USER smarttender
EXPOSE 8000
# tini reaps the zombie processes Celery's prefork pool leaves behind.
ENTRYPOINT ["/usr/bin/tini", "--"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://localhost:8000/health/live || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# -----------------------------------------------------------------------------
FROM browser-base AS runtime-browser

COPY --chown=smarttender:smarttender app ./app
COPY --chown=smarttender:smarttender config ./config
COPY --chown=smarttender:smarttender alembic ./alembic
COPY --chown=smarttender:smarttender alembic.ini pyproject.toml ./
COPY --chown=smarttender:smarttender scripts ./scripts

USER smarttender
EXPOSE 8000
ENTRYPOINT ["/usr/bin/tini", "--"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://localhost:8000/health/live || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
