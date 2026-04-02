from __future__ import annotations

from fastapi import FastAPI, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.services.data_provider import DataProvider

app = FastAPI(title="A Share Value Invest Tool API", version="0.6.0")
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


@app.get("/api/industries")
def api_industries():
    return {"items": provider.list_industries()}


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


@app.get("/api/company/{code}/price-history")
def api_company_price_history(
    code: str,
    period: str = Query(default="1y", pattern="^(?i)(1y|3y|5y)$"),
    adjust: str = Query(default="qfq", pattern="^(?i)(qfq|hfq|none)$"),
):
    return provider.price_history(code, period=period.lower(), adjust=adjust.lower())


@app.get("/api/company/{code}/structure")
def api_company_structure(
    code: str,
    report_date: str | None = Query(default=None, description="报告期，如 2024-12-31"),
):
    return provider.company_structure(code, report_date=report_date)


@app.get("/api/company/{code}/structure/export")
def api_company_structure_export(
    code: str,
    report_date: str | None = Query(default=None, description="报告期，如 2024-12-31"),
):
    csv_text = provider.export_structure_csv(code, report_date=report_date)
    return Response(content=csv_text, media_type="text/csv; charset=utf-8")


@app.get("/api/analysis/templates")
def api_analysis_templates():
    return {"items": provider.analysis_templates()}


@app.get("/api/company/{code}/analysis/template/{template_id}")
def api_company_analysis_template(
    code: str,
    template_id: str,
    limit: int = Query(default=8, ge=3, le=24),
):
    return provider.analysis_template_matrix(code, template_id=template_id, limit=limit)


@app.get("/api/company/{code}/analysis/template/{template_id}/export")
def api_company_analysis_template_export(
    code: str,
    template_id: str,
    limit: int = Query(default=8, ge=3, le=24),
):
    csv_text = provider.export_analysis_template_csv(code, template_id=template_id, limit=limit)
    return Response(content=csv_text, media_type="text/csv; charset=utf-8")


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


@app.get("/api/screener")
def api_screener(
    industry: str | None = Query(default=None, description="行业名，可空"),
    sample_limit: int = Query(default=80, ge=20, le=800, description="扫描样本上限"),
    result_limit: int = Query(default=50, ge=1, le=200, description="返回条目上限"),
    pe_min: float | None = Query(default=None),
    pe_max: float | None = Query(default=None),
    pb_min: float | None = Query(default=None),
    pb_max: float | None = Query(default=None),
    roe_min: float | None = Query(default=None),
    roe_max: float | None = Query(default=None),
    gross_margin_min: float | None = Query(default=None),
    gross_margin_max: float | None = Query(default=None),
    debt_ratio_min: float | None = Query(default=None),
    debt_ratio_max: float | None = Query(default=None),
    revenue_yoy_min: float | None = Query(default=None),
    revenue_yoy_max: float | None = Query(default=None),
    profit_yoy_min: float | None = Query(default=None),
    profit_yoy_max: float | None = Query(default=None),
    sort_by: str = Query(default="pe"),
    sort_dir: str = Query(default="asc", pattern="^(?i)(asc|desc)$"),
):
    return provider.screener(
        industry=industry,
        sample_limit=sample_limit,
        result_limit=result_limit,
        pe_min=pe_min,
        pe_max=pe_max,
        pb_min=pb_min,
        pb_max=pb_max,
        roe_min=roe_min,
        roe_max=roe_max,
        gross_margin_min=gross_margin_min,
        gross_margin_max=gross_margin_max,
        debt_ratio_min=debt_ratio_min,
        debt_ratio_max=debt_ratio_max,
        revenue_yoy_min=revenue_yoy_min,
        revenue_yoy_max=revenue_yoy_max,
        profit_yoy_min=profit_yoy_min,
        profit_yoy_max=profit_yoy_max,
        sort_by=sort_by,
        sort_dir=sort_dir.lower(),
    )


@app.get("/api/industry/ranking")
def api_industry_ranking(
    industry: str = Query(..., description="行业名"),
    sample_limit: int = Query(default=120, ge=20, le=1000),
    result_limit: int = Query(default=50, ge=1, le=200),
    sort_by: str = Query(default="roe"),
    sort_dir: str = Query(default="desc", pattern="^(?i)(asc|desc)$"),
):
    return provider.industry_ranking(
        industry=industry,
        sample_limit=sample_limit,
        result_limit=result_limit,
        sort_by=sort_by,
        sort_dir=sort_dir.lower(),
    )


@app.get("/api/health")
def health():
    return {"ok": True}
