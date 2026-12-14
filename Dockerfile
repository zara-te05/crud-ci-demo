# ---------- Etapa base: dependencias comunes ----------
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src

# ---------- Etapa test: lint + tests (para CI) ----------
# docker build --target test .
FROM base AS test
RUN pip install -e ".[dev]"
COPY tests ./tests
RUN ruff check . && ruff format --check . && pytest

# ---------- Etapa runtime: imagen final ----------
FROM base AS runtime
RUN pip install . \
    && useradd --create-home --uid 1000 app \
    && mkdir /data && chown app:app /data
USER app
WORKDIR /data
VOLUME ["/data"]
ENTRYPOINT ["crud-app", "--db", "/data/tasks.db"]
CMD ["list"]
