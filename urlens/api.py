import json
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .adapters import matrix
from .analysis import analyze, canonical
from .core import LIMIT
from .simulation import Scenario, simulate

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="URLens")
Text = Annotated[str, Field(max_length=LIMIT)]


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    url: Text
    base: Text | None = None
    other: Text | None = None
    allow: list[
        Annotated[
            str, Field(max_length=254, pattern=r"^[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)*\.?$")
        ]
    ] = Field(default_factory=list, max_length=32)


def replay(doc):
    try:
        fresh = analyze(**Query.model_validate(doc["request"]).model_dump())
        return canonical(fresh) == canonical(doc)
    except (TypeError, KeyError, ValueError, RecursionError):
        return False


def strict_json(raw):
    def unique(items):
        obj = dict(items)
        if len(obj) != len(items):
            raise ValueError("Duplicate JSON key")
        return obj

    payload = json.loads(raw, object_pairs_hook=unique)
    pending = [(payload, 0)]
    while pending:
        item, depth = pending.pop()
        if isinstance(item, (list, dict)):
            # Depth counts enclosing containers, even when this one is empty.
            if depth >= 32:
                raise ValueError("JSON nesting limit")
            pending.extend(
                (child, depth + 1)
                for child in (item.values() if isinstance(item, dict) else item)
            )
    json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
    return payload


@app.middleware("http")
async def limit(request: Request, call_next):
    if request.method == "POST":
        data = bytearray()
        async for chunk in request.stream():
            data.extend(chunk)
            if len(data) > 2_000_000:
                return JSONResponse({"detail": "Body too large"}, 413)
        try:
            # Reject malformed Unicode and deeply nested JSON before validation.
            strict_json(data)
        except (ValueError, RecursionError):
            return JSONResponse({"detail": "Invalid JSON"}, 400)
        request._body = bytes(data)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/api/analyze")
def inspect(q: Query):
    return analyze(**q.model_dump())


@app.post("/api/simulate")
def simulate_chain(scenario: Scenario):
    return simulate(scenario)


@app.post("/api/matrix")
def compare(q: Query):
    return matrix(q.url, q.base)


@app.post("/api/replay")
def verify(doc: dict):
    return {"verified": replay(doc)}


@app.get("/api/report")
def report():
    path = ROOT / "report.json"
    return (
        json.loads(path.read_text())
        if path.exists()
        else {"status": "Run uv run verify.py to measure this checkout."}
    )


@app.get("/")
def home():
    return FileResponse(ROOT / "web/index.html")


app.mount(
    "/developers",
    StaticFiles(directory=ROOT / "web" / "developers", html=True),
    name="developers",
)
app.mount("/assets", StaticFiles(directory=ROOT / "web"), name="assets")
