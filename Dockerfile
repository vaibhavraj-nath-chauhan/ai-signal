# ╔══════════════════════════════════════════════════════════════════════════╗
# ║                       AI Signal — Production Image                       ║
# ║                                                                          ║
# ║  Multi-stage build:                                                      ║
# ║   1. builder  — installs Python deps with build toolchain                ║
# ║   2. runtime  — minimal image, runs as non-root user                     ║
# ╚══════════════════════════════════════════════════════════════════════════╝

# ── Base ──────────────────────────────────────────────────────────────────────
FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app


# ── Builder (pulls compiled wheels for lxml etc.) ─────────────────────────────
FROM base AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
        libxml2-dev \
        libxslt-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --user --no-warn-script-location -r requirements.txt


# ── Runtime ───────────────────────────────────────────────────────────────────
FROM base AS runtime

# lxml / trafilatura need libxml2 + libxslt at runtime (no -dev needed)
RUN apt-get update && apt-get install -y --no-install-recommends \
        libxml2 \
        libxslt1.1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 1001 aisignal \
    && useradd  --system --uid 1001 --gid 1001 --no-create-home aisignal

# Pull in the user-installed packages from the builder stage
COPY --from=builder /root/.local /home/aisignal/.local
ENV PATH=/home/aisignal/.local/bin:$PATH

# Application code (excluded by .dockerignore: data, .env, credentials, .venv)
COPY --chown=aisignal:aisignal . .

# Pre-create runtime directories so bind mounts and the doctor script don't
# trip over missing paths. credentials/ is ALSO created so a missing host-side
# bind mount doesn't break the image.
RUN mkdir -p data/logs data/raw_emails data/links data/scraped credentials \
    && chown -R aisignal:aisignal /app

USER aisignal

ENTRYPOINT ["python", "run.py"]
CMD []
