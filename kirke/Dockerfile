# Kirke desk: one image for the API, the queue worker and Studio (the owner's chat).
#
#   docker build -t kirke-desk --build-arg GIT_SHA=$(git rev-parse HEAD) .
#   docker run --env-file .env -p 8100:8100 kirke-desk                 # kirke-api
#   docker run --env-file .env kirke-desk python main.py worker        # kirke-worker
#   docker run --env-file .env -p 8200:8200 kirke-desk python main.py studio   # kirke-studio
#
# The worker prints pages to PDF with WeasyPrint (a library, no browser).
# Runs as an unprivileged user. Studio's web page is built in a first stage and only its files are kept.
FROM node:22-slim AS studio
WORKDIR /studio
COPY studio/package.json studio/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY studio/ ./
RUN npm run build

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PIP_NO_CACHE_DIR=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    KIRKE_ENV=server

WORKDIR /srv/kirke

# Pango and HarfBuzz lay out the PDF (WeasyPrint); DejaVu covers glyphs the web fonts lack.
RUN apt-get update \
 && apt-get install -y --no-install-recommends tzdata ca-certificates libatomic1 \
      libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10002 kirke \
 && mkdir -p logs && chown kirke:kirke /srv/kirke logs

COPY requirements.txt .
RUN pip install -r requirements.txt

# The files arrive owned by kirke: a chown afterwards would copy every file into a second layer.
COPY --chown=kirke:kirke . .
COPY --chown=kirke:kirke --from=studio /studio/dist studio/dist

# The commit this image was built from; /health reports it, and the deploy checks it.
ARG GIT_SHA=""
ENV GIT_SHA=${GIT_SHA}

USER kirke
EXPOSE 8100
CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8100"]
