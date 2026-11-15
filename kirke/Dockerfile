# Kirke desk: one image for the API and the queue worker.
#
#   docker build -t kirke-desk --build-arg GIT_SHA=$(git rev-parse HEAD) .
#   docker run --env-file .env -p 8100:8100 kirke-desk                 # kirke-api
#   docker run --env-file .env kirke-desk python main.py worker        # kirke-worker
#
# The worker prints each report to PDF with Chromium, so the image carries it.
# Runs as an unprivileged user.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    MPLCONFIGDIR=/tmp/matplotlib \
    KIRKE_ENV=server

WORKDIR /srv/kirke

RUN apt-get update \
 && apt-get install -y --no-install-recommends tzdata ca-certificates libatomic1 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10002 kirke

COPY requirements.txt .
RUN pip install --upgrade pip \
 && pip install -r requirements.txt \
 && python -m playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*

COPY . .
RUN mkdir -p logs storage && chown -R kirke:kirke /srv/kirke /ms-playwright

# The commit this image was built from; /health reports it, and the deploy checks it.
ARG GIT_SHA=""
ENV GIT_SHA=${GIT_SHA}

USER kirke
EXPOSE 8100
CMD ["uvicorn", "desk.api.main:app", "--host", "0.0.0.0", "--port", "8100"]
