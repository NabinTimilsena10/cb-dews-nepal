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
COPY requirements/ requirements/
RUN pip install --no-cache-dir -r requirements/dev.txt

COPY . .

# Development server. A production server will be added at deployment.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
