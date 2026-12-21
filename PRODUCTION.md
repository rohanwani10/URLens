# URLens production API

Use one worker per container and keep the developer playground on loopback.
The production factory excludes the playground, generated reports, interactive
docs and static assets. Only the four JSON POST endpoints in the table below
are exposed to client credentials. All operate offline.

| Path | Result |
| --- | --- |
| /api/analyze | Parsed URL, policy decision and optional comparison |
| /api/replay | Verification of an analysis document |
| /api/matrix | Python, Node and URLens interpretations |
| /api/simulate | Guard decision based on supplied observations |

## Start and deploy

1. Generate a separate high-entropy token for each application and monitoring.
   For example, run `python -c "import secrets; print(secrets.token_urlsafe(32))"`
   separately for each key in a private terminal. Store the results in the
   deployment secret manager. Do not commit them or bake them into images.
2. Inject `URLENS_KEYS` as a JSON array of 1–64 unique client tokens and
   `URLENS_MONITOR_KEY` as a separate plain token. Each token must be 32–128
   ASCII letters, digits, underscores or hyphens. Startup checks the format,
   uniqueness and availability of Node. Rotate by updating secrets and rolling
   out fresh workers. Client tokens can overlap during rotation.
3. Run the following commands with the variables already exported. Bind to
   loopback behind a TLS gateway. Disable request-body, query and credential
   logging there. Apply connection and header timeouts and global quotas at
   the gateway. Keep the backend inaccessible to direct external traffic.

```sh
docker build -t urlens:local .
docker run --rm -p 127.0.0.1:8742:8000 --read-only --cap-drop=ALL --security-opt=no-new-privileges -e URLENS_KEYS -e URLENS_MONITOR_KEY urlens:local
```

Without Docker, the equivalent server command is
`uv run --locked uvicorn urlens.production:create_app --factory --host 127.0.0.1 --port 8742 --no-access-log --no-proxy-headers --limit-concurrency 64 --timeout-keep-alive 5`.

Send a single `Authorization: Bearer <token>` header and
`Content-Type: application/json` on client requests. Treat responses as sensitive.
URL inputs and credentials embedded in them can appear in the result. Use a
separate deployment for each isolation boundary. Keys have independent quotas
and the same client permissions. Workers share CPU, memory and aggregate metrics.
There is no persistent tenant data store.

## Limits and operations

- Each key can make 120 requests per rolling minute per worker. A 429 response
  includes Retry-After. Unauthenticated requests need gateway throttling.
- Each worker admits 16 active API handlers. Additional work receives 503.
  At most four Node comparisons run simultaneously per process, each with a
  two-second timeout. On saturation or timeout the matrix marks Node unavailable
  and the guard blocks checks requiring Node agreement.
- The production POST body limit is 131,072 bytes, with ten seconds to read
  the body. Requests must stay within 32 JSON container levels and 4096 Unicode
  scalars per URL. The local playground retains its 2,000,000-byte body limit.
- GET /healthz and /readyz need no token. Readiness caches the Node comparison
  probe for 15 seconds. Restrict probes to the orchestrator at the gateway.
  GET /metrics requires the monitoring bearer token. It returns process-local
  status counts, cumulative seconds to response headers and active API work.
  Restart resets counters and quotas. Logs contain route labels, status and
  duration in milliseconds. Monitor 429, 503, 500, readiness and p95 latency.
- Run the container with egress denied, for example with the supplied
  deny-egress.yaml and a matching pod label. Apply resource limits based on
  representative load. Run the isolated smoke test before promoting an image.
  If checks regress, restore the last verified authenticated image and matching
  secrets. If none exists, remove the route until recovery.

## Reproduce checks

Run `uv run --locked verify.py` for correctness and production regression tests.
Run `docker build -t urlens:smoke .` then `uv run --locked smoke_container.py`
to test an unprivileged, read-only container with networking disabled.
Run `uv run --locked benchmark.py` separately. The benchmark starts a temporary
loopback Uvicorn server with fresh keys, raises its client quota to 5000,
suppresses request logs and opens a new HTTP connection for every sample.
It checks result contents and fails on unexpected responses. It measures short
local runs without TLS, gateway overhead, sustained load or remote traffic.
