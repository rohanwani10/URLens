FROM node:24-bookworm-slim AS node
FROM python:3.12-slim-bookworm
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=ghcr.io/astral-sh/uv:0.10.5 /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY urlens ./urlens
COPY web ./web
COPY report.json ./
USER 65534:65534
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn","urlens.api:app","--host","0.0.0.0"]
