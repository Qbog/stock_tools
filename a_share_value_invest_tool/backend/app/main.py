from __future__ import annotations

from fastapi import FastAPI, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.services.data_provider import DataProvider

app = FastAPI(title="A Share Value Invest Tool API", version="0.3.0")
provider = DataProvider()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CompareRequest(BaseModel):
    codes: list[str]


@app.get("/api/search")
def api_search(q: str = Query(default="", description="股票代码或名称关键字")):
    return {"items": provider.search(q)}


@app.get("/api/company/{code}")
def api_company(code: str):
    return provider.company(code)


@app.get("/api/company/{code}/peers")
def api_company_peers(code: str, limit: int = Query(default=12, ge=1, le=50)):
    return provider.peers(code, limit=limit)


@app.get("/api/company/{code}/trend")
def api_company_trend(code: str, limit: int = Query(default=8, ge=3, le=20)):
    return provider.trend(code, limit=limit)


@app.get("/api/company/{code}/industry-overview")
def api_company_industry_overview(code: str, limit: int = Query(default=20, ge=5, le=50)):
    return provider.industry_overview(code, limit=limit)


@app.get("/api/compare")
def api_compare(codes: str = Query(..., description="逗号分隔，如 600519.SH,000858.SZ")):
    parsed = [c.strip() for c in codes.split(",") if c.strip()]
    return {"items": provider.compare(parsed)}


@app.post("/api/compare")
def api_compare_post(payload: CompareRequest):
    parsed = [c.strip() for c in payload.codes if c and c.strip()]
    return {"items": provider.compare(parsed)}


@app.get("/api/compare/export")
def api_compare_export(codes: str = Query(..., description="逗号分隔，如 600519.SH,000858.SZ")):
    parsed = [c.strip() for c in codes.split(",") if c.strip()]
    csv_text = provider.export_compare_csv(parsed)
    return Response(content=csv_text, media_type="text/csv; charset=utf-8")


@app.get("/api/health")
def health():
    return {"ok": True}
