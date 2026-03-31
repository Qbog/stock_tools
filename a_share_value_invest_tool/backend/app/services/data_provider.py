from __future__ import annotations

import copy
import csv
import io
import re
from datetime import date, timedelta
from functools import lru_cache
from statistics import median
from typing import Any

try:
    import akshare as ak
except Exception:  # pragma: no cover
    ak = None

try:
    import efinance as ef
except Exception:  # pragma: no cover
    ef = None

try:
    import baostock as bs
except Exception:  # pragma: no cover
    bs = None


_STOCK_CODE_RE = re.compile(r"^(?:sh\.(600|601|603|605|688)\d{3}|sz\.(000|001|002|003|300|301)\d{3}|bj\.\d{6})$", re.I)


def _code6(code: str) -> str:
    txt = str(code or "").strip()
    txt = txt.replace("SH.", "").replace("SZ.", "").replace("BJ.", "")
    txt = txt.replace("sh.", "").replace("sz.", "").replace("bj.", "")
    if "." in txt:
        txt = txt.split(".", 1)[0]
    return txt


def _ts_code(code: str) -> str:
    c6 = _code6(code)
    if not c6:
        return ""
    if c6.startswith(("8", "4")):
        return f"{c6}.BJ"
    if c6.startswith(("5", "6", "9")):
        return f"{c6}.SH"
    return f"{c6}.SZ"


def _bs_code(code: str) -> str:
    c6 = _code6(code)
    if not c6:
        return ""
    if c6.startswith(("5", "6", "9")):
        return f"sh.{c6}"
    if c6.startswith(("8", "4")):
        return f"bj.{c6}"
    return f"sz.{c6}"


def _to_float(value: Any) -> float | None:
    if value is None or value is False:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text or text.lower() in {"none", "nan", "false", "null", "--"}:
        return None
    mult = 1.0
    is_percent = False
    if text.endswith("%"):
        is_percent = True
        text = text[:-1]
    if text.endswith("万亿"):
        mult = 1e12
        text = text[:-2]
    elif text.endswith("亿"):
        mult = 1e8
        text = text[:-1]
    elif text.endswith("万"):
        mult = 1e4
        text = text[:-1]
    elif text.endswith("元"):
        text = text[:-1]
    text = text.replace(",", "")
    try:
        num = float(text) * mult
        return num if not is_percent else float(text)
    except Exception:
        return None


def _median_of(items: list[dict[str, Any]], key: str) -> float | None:
    vals = [float(x[key]) for x in items if x.get(key) is not None]
    return median(vals) if vals else None


def _rank(items: list[dict[str, Any]], key: str, target_code: str, *, reverse: bool) -> int | None:
    rows = [x for x in items if x.get(key) is not None]
    if not rows:
        return None
    rows = sorted(rows, key=lambda x: float(x[key]), reverse=reverse)
    for idx, row in enumerate(rows, 1):
        if row.get("code") == target_code:
            return idx
    return None


def _valuation_band(pe: float | None, pb: float | None, ps: float | None) -> str:
    if pe is not None and pe > 0 and pe <= 15:
        return "低估值"
    if pb is not None and pb <= 1.5:
        return "低PB"
    if pe is not None and pe >= 35:
        return "高估值"
    if ps is not None and ps >= 8:
        return "高PS"
    return "估值中性"


def _quality_band(roe: float | None, gross_margin: float | None, debt_ratio: float | None) -> str:
    if roe is not None and roe >= 20 and (debt_ratio is None or debt_ratio <= 40):
        return "高质量"
    if debt_ratio is not None and debt_ratio >= 75:
        return "高杠杆"
    if gross_margin is not None and gross_margin >= 60:
        return "高毛利"
    return "质量中性"


def _growth_band(revenue_yoy: float | None, profit_yoy: float | None) -> str:
    if revenue_yoy is not None and profit_yoy is not None and revenue_yoy >= 15 and profit_yoy >= 15:
        return "高增长"
    if revenue_yoy is not None and profit_yoy is not None and revenue_yoy < 0 and profit_yoy < 0:
        return "负增长"
    return "增长中性"


@lru_cache(maxsize=1)
def _industry_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if bs is None:
        return rows
    try:
        lg = bs.login()
        if lg.error_code != "0":
            return rows
        rs = bs.query_stock_industry()
        while rs.error_code == "0" and rs.next():
            code, name, industry, source = rs.get_row_data()[1:5]
            if not _STOCK_CODE_RE.match(code):
                continue
            rows.append(
                {
                    "code": _code6(code),
                    "ts_code": _ts_code(code),
                    "name": name,
                    "industry": industry,
                    "source": source,
                    "market": code.split(".", 1)[0].upper(),
                }
            )
    except Exception:
        rows = []
    finally:
        try:
            bs.logout()
        except Exception:
            pass
    dedup: dict[str, dict[str, Any]] = {}
    for row in rows:
        dedup[row["code"]] = row
    return sorted(dedup.values(), key=lambda x: x["code"])


@lru_cache(maxsize=1)
def _stock_name_index() -> list[dict[str, Any]]:
    return _industry_rows() or []


class DataProvider:
    def __init__(self) -> None:
        self._company_cache: dict[str, dict[str, Any]] = {}

    def search(self, keyword: str) -> list[dict[str, Any]]:
        kw = str(keyword or "").strip().lower()
        items = _stock_name_index()
        if not kw:
            return items[:20]
        out = [
            item
            for item in items
            if kw in item["code"].lower()
            or kw in item["ts_code"].lower()
            or kw in str(item.get("name") or "").lower()
            or kw in str(item.get("industry") or "").lower()
        ]
        return out[:20]

    def _ak_individual_info(self, code6: str) -> dict[str, Any]:
        if ak is None:
            return {}
        try:
            df = ak.stock_individual_info_em(symbol=code6)
            if df is None or df.empty:
                return {}
            return {str(row["item"]): row["value"] for _, row in df.iterrows()}
        except Exception:
            return {}

    def _ak_financial_df(self, code6: str):
        if ak is None:
            return None
        try:
            return ak.stock_financial_abstract_ths(symbol=code6, indicator="按报告期")
        except Exception:
            return None

    def _ak_financial_latest(self, code6: str) -> dict[str, Any]:
        df = self._ak_financial_df(code6)
        if df is None or df.empty:
            return {}
        return df.iloc[-1].to_dict()

    def _ak_latest_price(self, code6: str) -> tuple[float | None, str | None]:
        if ak is None:
            return None, None
        try:
            start = (date.today() - timedelta(days=45)).strftime("%Y%m%d")
            end = date.today().strftime("%Y%m%d")
            df = ak.stock_zh_a_hist(symbol=code6, period="daily", start_date=start, end_date=end, adjust="qfq")
            if df is None or df.empty:
                return None, None
            row = df.iloc[-1].to_dict()
            return _to_float(row.get("收盘")), str(row.get("日期"))
        except Exception:
            return None, None

    def _bs_latest_price(self, code6: str) -> tuple[float | None, str | None]:
        if bs is None:
            return None, None
        try:
            lg = bs.login()
            if lg.error_code != "0":
                return None, None
            start = (date.today() - timedelta(days=45)).strftime("%Y-%m-%d")
            end = date.today().strftime("%Y-%m-%d")
            rs = bs.query_history_k_data_plus(_bs_code(code6), "date,code,close", start_date=start, end_date=end, frequency="d", adjustflag="2")
            rows: list[list[str]] = []
            while rs.error_code == "0" and rs.next():
                rows.append(rs.get_row_data())
            if not rows:
                return None, None
            d, _, close = rows[-1]
            return _to_float(close), d
        except Exception:
            return None, None
        finally:
            try:
                bs.logout()
            except Exception:
                pass

    def _build_company(self, code: str) -> dict[str, Any]:
        c6 = _code6(code)
        tscode = _ts_code(c6)
        info_row = next((x for x in _stock_name_index() if x["code"] == c6), None)
        ind = self._ak_individual_info(c6)
        fin = self._ak_financial_latest(c6)
        latest_price, trade_date = self._ak_latest_price(c6)
        if latest_price is None:
            latest_price, trade_date = self._bs_latest_price(c6)

        total_shares = _to_float(ind.get("总股本"))
        total_mv = _to_float(ind.get("总市值"))
        circ_mv = _to_float(ind.get("流通市值"))
        eps = _to_float(fin.get("基本每股收益"))
        bvps = _to_float(fin.get("每股净资产"))
        revenue = _to_float(fin.get("营业总收入"))
        net_profit = _to_float(fin.get("净利润"))
        ocf_per_share = _to_float(fin.get("每股经营现金流"))
        roe = _to_float(fin.get("净资产收益率"))
        gross_margin = _to_float(fin.get("销售毛利率"))
        debt_ratio = _to_float(fin.get("资产负债率"))
        revenue_yoy = _to_float(fin.get("营业总收入同比增长率"))
        profit_yoy = _to_float(fin.get("净利润同比增长率"))
        current_ratio = _to_float(fin.get("流动比率"))
        quick_ratio = _to_float(fin.get("速动比率"))
        dividend_yield = _to_float(ind.get("股息率"))

        if total_mv is None and latest_price and total_shares:
            total_mv = latest_price * total_shares
        pe = latest_price / eps if latest_price and eps and eps > 0 else None
        pb = latest_price / bvps if latest_price and bvps and bvps > 0 else None
        ps = total_mv / revenue if total_mv and revenue and revenue > 0 else None
        ocf_total = (ocf_per_share * total_shares) if ocf_per_share and total_shares else None

        labels = {
            "valuation": _valuation_band(pe, pb, ps),
            "quality": _quality_band(roe, gross_margin, debt_ratio),
            "growth": _growth_band(revenue_yoy, profit_yoy),
        }

        return {
            "code": tscode,
            "info": {
                "ts_code": tscode,
                "symbol": c6,
                "name": (ind.get("股票简称") or (info_row or {}).get("name")),
                "industry": (ind.get("行业") or (info_row or {}).get("industry")),
                "market": (info_row or {}).get("market"),
                "list_date": ind.get("上市时间"),
            },
            "metrics": {
                "price": latest_price,
                "trade_date": trade_date,
                "total_mv": total_mv,
                "circ_mv": circ_mv,
                "pe": pe,
                "pb": pb,
                "ps": ps,
                "dividend_yield": dividend_yield,
                "revenue": revenue,
                "revenue_yoy": revenue_yoy,
                "net_profit": net_profit,
                "profit_yoy": profit_yoy,
                "roe": roe,
                "gross_margin": gross_margin,
                "debt_ratio": debt_ratio,
                "operating_cf_per_share": ocf_per_share,
                "operating_cf": ocf_total,
                "current_ratio": current_ratio,
                "quick_ratio": quick_ratio,
                "report_date": fin.get("报告期"),
            },
            "labels": labels,
        }

    def company(self, code: str) -> dict[str, Any]:
        tscode = _ts_code(code)
        if tscode not in self._company_cache:
            self._company_cache[tscode] = self._build_company(code)
        return copy.deepcopy(self._company_cache[tscode])

    def compare(self, codes: list[str]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for code in codes:
            item = self.company(code)
            result.append(
                {
                    "code": item.get("code"),
                    "name": item.get("info", {}).get("name"),
                    "industry": item.get("info", {}).get("industry"),
                    **item.get("metrics", {}),
                    **{f'label_{k}': v for k, v in item.get('labels', {}).items()},
                }
            )
        return result

    def peers(self, code: str, limit: int = 12) -> dict[str, Any]:
        c6 = _code6(code)
        info_row = next((x for x in _stock_name_index() if x["code"] == c6), None)
        industry = (info_row or {}).get("industry")
        if not industry:
            company = self.company(code)
            industry = company.get("info", {}).get("industry")
        if not industry:
            return {"industry": None, "items": []}
        peer_codes = [x["ts_code"] for x in _stock_name_index() if x.get("industry") == industry]
        peer_codes = [x for x in peer_codes if x]
        target = _ts_code(c6)
        ordered = [target] + [x for x in peer_codes if x != target]
        return {"industry": industry, "items": self.compare(ordered[:limit])}

    def trend(self, code: str, limit: int = 8) -> dict[str, Any]:
        c6 = _code6(code)
        df = self._ak_financial_df(c6)
        if df is None or df.empty:
            return {"items": []}
        out: list[dict[str, Any]] = []
        mapping = {
            "营业总收入": "revenue",
            "净利润": "net_profit",
            "净资产收益率": "roe",
            "销售毛利率": "gross_margin",
            "资产负债率": "debt_ratio",
            "每股经营现金流": "operating_cf_per_share",
        }
        for _, row in df.tail(limit).iterrows():
            item = {"report_date": row.get("报告期")}
            for src, dst in mapping.items():
                item[dst] = _to_float(row.get(src))
            out.append(item)
        return {"items": out}

    def industry_overview(self, code: str, limit: int = 20) -> dict[str, Any]:
        peer_payload = self.peers(code, limit=limit)
        items = peer_payload.get("items", [])
        target = _ts_code(code)
        if not items:
            return {"industry": None, "count": 0, "stats": {}, "ranks": {}}
        stats = {
            "median_pe": _median_of(items, "pe"),
            "median_pb": _median_of(items, "pb"),
            "median_ps": _median_of(items, "ps"),
            "median_roe": _median_of(items, "roe"),
            "median_gross_margin": _median_of(items, "gross_margin"),
            "median_debt_ratio": _median_of(items, "debt_ratio"),
        }
        ranks = {
            "pe_low_rank": _rank(items, "pe", target, reverse=False),
            "pb_low_rank": _rank(items, "pb", target, reverse=False),
            "roe_high_rank": _rank(items, "roe", target, reverse=True),
            "gross_margin_high_rank": _rank(items, "gross_margin", target, reverse=True),
            "debt_ratio_low_rank": _rank(items, "debt_ratio", target, reverse=False),
            "revenue_high_rank": _rank(items, "revenue", target, reverse=True),
            "profit_high_rank": _rank(items, "net_profit", target, reverse=True),
        }
        return {
            "industry": peer_payload.get("industry"),
            "count": len(items),
            "stats": stats,
            "ranks": ranks,
            "items": items,
        }

    def export_compare_csv(self, codes: list[str]) -> str:
        items = self.compare(codes)
        fields = [
            "code", "name", "industry", "price", "pe", "pb", "ps", "dividend_yield",
            "revenue", "net_profit", "roe", "gross_margin", "debt_ratio", "label_valuation", "label_quality", "label_growth"
        ]
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fields)
        writer.writeheader()
        for item in items:
            writer.writerow({k: item.get(k) for k in fields})
        return buf.getvalue()
