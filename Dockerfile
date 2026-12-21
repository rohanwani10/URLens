FROM node:24-bookworm-slim AS node
FROM python:3.12-slim-bookworm
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=ghcr.io/astral-sh/uv:0.10.5 /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --extra app
COPY urlens ./urlens
COPY web ./web
USER 65534:65534
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD ["/app/.venv/bin/python","-c","import http.client as h; c=h.HTTPConnection('127.0.0.1',8000,timeout=3); c.request('GET','/readyz'); exit(c.getresponse().status != 200)"]
CMD ["/app/.venv/bin/uvicorn","urlens.production:create_app","--factory","--host","0.0.0.0","--no-access-log","--no-proxy-headers","--limit-concurrency","64","--timeout-keep-alive","5"]
