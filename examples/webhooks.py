"""Offline FastAPI preflight for a partner webhook registration form."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from urlens.analysis import analyze

app = FastAPI(title="Partner webhook preflight")
PARTNERS = ["hooks.example.org"]


class Registration(BaseModel):
    callback: str


@app.post("/webhooks/preview")
def preview(request: Registration):
    proof = analyze(request.callback, allow=PARTNERS)
    reasons = proof["policy"]["reasons"].copy()
    result = proof["result"]
    if result["ok"] and result["record"]["fragment"] is not None:
        reasons.append("fragment")
    if reasons:
        raise HTTPException(status_code=422, detail=reasons)
    return {"canonical": result["href"]}
