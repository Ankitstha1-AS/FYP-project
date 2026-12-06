# Offline ML environment: training, evaluation and EDA notebooks (AGENTS.md §5.2).
FROM docker.io/library/python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLBACKEND=Agg
WORKDIR /work

# scikit-surprise ships no Linux wheels, so it compiles: needs a C/C++ toolchain.
RUN --mount=type=cache,target=/var/cache/apt \
    apt-get update && apt-get install -y --no-install-recommends gcc g++ && \
    rm -rf /var/lib/apt/lists/*

COPY pyproject.toml /tmp/ml/pyproject.toml
RUN --mount=type=cache,target=/root/.cache/pip \
    mkdir -p /tmp/ml/src && touch /tmp/ml/src/__init__.py && \
    pip install "/tmp/ml[dev]" && rm -rf /tmp/ml
