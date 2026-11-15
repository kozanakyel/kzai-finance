# KZAI Finance — one image for the read-only API and the daily runner.
#
#   docker build -t kzai --build-arg GIT_SHA=$(git rev-parse --short HEAD) .
#   docker run --env-file .env -p 8000:8000 kzai                       # API
#   docker run --env-file .env kzai python scripts/daily_run.py --skip-if-exists   # runner
#
# Runs as an unprivileged user; nothing is written inside the image except logs/.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Europe/Istanbul \
    KZAI_TZ=Europe/Istanbul

WORKDIR /srv/kzai

# git is only needed if someone runs it against a checkout; the API reads GIT_SHA instead.
RUN apt-get update \
 && apt-get install -y --no-install-recommends tzdata ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 kzai

# supercronic is the scheduler the kzai-jobs container runs (deploy/crontab); pinned by checksum.
ADD --chmod=755 \
    --checksum=sha256:cc232108374e8e2b537045f2d5eaa1229f619db314c3ba6a14d38b35dc0aa123 \
    https://github.com/aptible/supercronic/releases/download/v0.2.51/supercronic-linux-amd64 \
    /usr/local/bin/supercronic

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .
RUN mkdir -p logs && chown -R kzai:kzai /srv/kzai

ARG GIT_SHA=""
ENV GIT_SHA=${GIT_SHA}

USER kzai
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
