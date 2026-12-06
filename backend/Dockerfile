FROM docker.io/library/python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Install dependencies before copying source, so code changes don't re-download packages.
# The cache mount keeps downloaded wheels between builds (the connection here is slow).
COPY pyproject.toml ./
ARG INSTALL_DEV=false
RUN --mount=type=cache,target=/root/.cache/pip \
    mkdir -p app && touch app/__init__.py && \
    if [ "$INSTALL_DEV" = "true" ]; then pip install -e ".[dev]"; else pip install .; fi

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
