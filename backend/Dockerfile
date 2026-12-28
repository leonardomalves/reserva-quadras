# @author      Leonardo Lima (KREV)
# @github      https://github.com/leonardomalves
#
# @project     embarca-quadras
# @file        Dockerfile
# @description Multi-stage image: base deps, test stage (pytest) and the final non-root runtime stage.
#
# Copyright (c) 2026 Leonardo Lima

FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt

# Test stage: docker compose --profile test run --rm api-test (runs pytest against TEST_DATABASE_URL).
FROM base AS test
COPY requirements-dev.txt ./
RUN pip install -r requirements-dev.txt
COPY . .
CMD ["pytest"]

# Final runtime stage: must stay last, it is the default build target.
FROM base AS final
RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app
COPY quadras ./quadras
COPY migrations ./migrations
COPY alembic.ini wsgi.py entrypoint.sh ./
USER app
EXPOSE 8000
ENTRYPOINT ["sh", "/app/entrypoint.sh"]
