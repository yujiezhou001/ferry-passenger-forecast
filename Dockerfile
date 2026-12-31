# Step 1: install the packages from uv.lock
FROM python:3.12-slim AS packages

COPY --from=ghcr.io/astral-sh/uv:0.12.3 /uv /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache

# Step 2: a clean image with only what the service needs
FROM python:3.12-slim

WORKDIR /app
COPY --from=packages /app/.venv .venv
COPY predict.py features.py network.py model.bin ./
COPY static static

# Do not run the service as the administrator
USER 1000

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 9696
CMD ["uvicorn", "predict:app", "--host", "0.0.0.0", "--port", "9696"]
