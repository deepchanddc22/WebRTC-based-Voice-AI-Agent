FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS build
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --compile-bytecode

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY --from=build /app/.venv .venv
COPY pyproject.toml app.py ./
COPY src src
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
RUN useradd --system app
USER app
EXPOSE 8000
CMD ["fastapi", "run", "--port", "8000"]
