# Debian "trixie" is named explicitly because the library package names below depend on it.
FROM python:3.12-slim-trixie

# Show log output immediately; do not write .pyc files into the mounted code folder.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Map libraries that GeoDjango needs: GDAL, GEOS and PROJ.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgdal36 libgeos-c1t64 libproj25 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copied before the code so Docker only reinstalls packages when this folder changes.
# The cache mount keeps downloaded packages between builds (outside the image), so a rebuild
# or a retry after a network error does not download everything again.
# pip: wait longer and retry more on a slow or unstable connection.
ENV PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10
COPY requirements/ requirements/
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements/dev.txt

COPY . .

# Development server. The demo profile (docker-compose.yml) runs gunicorn instead.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
