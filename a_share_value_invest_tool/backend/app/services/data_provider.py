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

_SORTABLE_FIELDS = {
    "code",
    "name",
    "industry",
    "price",
    "pe",
    "pb",
    "ps",
    "dividend_yield",
    "revenue",
    "net_profit",
    "roe",
    "gross_margin",
    "debt_ratio",
    "revenue_yoy",
    "profit_yoy",
}

_FIN_FIELD_CANDIDATES = {
    "revenue": ["营业总收入", "营业收入"],
    "net_profit": ["净利润", "归母净利润", "归属于母公司股东的净利润"],
    "roe": ["净资产收益率", "ROE"],
    "gross_margin": ["销售毛利率", "毛利率"],
    "debt_ratio": ["资产负债率"],
    "operating_cf_per_share": ["每股经营现金流"],
    "revenue_yoy": ["营业总收入同比增长率", "营业收入同比增长率"],
    "profit_yoy": ["净利润同比增长率", "归母净利润同比增长率"],
    "current_ratio": ["流动比率"],
    "quick_ratio": ["速动比率"],
    "current_assets": ["流动资产", "流动资产合计"],
    "non_current_assets": ["非流动资产", "非流动资产合计"],
    "total_assets": ["资产总计", "总资产"],
    "current_liabilities": ["流动负债", "流动负债合计"],
    "non_current_liabilities": ["非流动负债", "非流动负债合计"],
    "total_liabilities": ["负债合计", "总负债"],
    "equity": ["股东权益合计", "所有者权益", "归属于母公司股东权益", "归属母公司股东权益合计", "净资产"],
}

_ANALYSIS_TEMPLATES = {
    "value_quality_growth": {
        "name": "价值-质量-成长",
        "columns": ["pe", "pb", "roe", "gross_margin", "debt_ratio", "revenue_yoy", "profit_yoy"],
    },
    "cashflow_profitability": {
        "name": "现金流-盈利",
        "columns": ["revenue", "net_profit", "operating_cf_per_share", "roe", "current_ratio", "quick_ratio"],
    },
    "structure_safety": {
        "name": "结构-安全",
        "columns": ["current_assets", "non_current_assets", "current_liabilities", "non_current_liabilities", "equity", "debt_ratio"],
    },
}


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


def _first_non_null_number(row: dict[str, Any], candidates: list[str]) -> float | None:
    for key in candidates:
        num = _to_float(row.get(key))
        if num is not None:
            return num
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


def _in_range(value: Any, min_value: float | None, max_value: float | None) -> bool:
    num = _to_float(value)
    if num is None:
        return False
    if min_value is not None and num < min_value:
        return False
    if max_value is not None and num > max_value:
        return False
    return True


def _sort_rows(items: list[dict[str, Any]], sort_by: str, sort_dir: str) -> list[dict[str, Any]]:
    key = sort_by if sort_by in _SORTABLE_FIELDS else "pe"
    reverse = str(sort_dir or "asc").lower() == "desc"
    present = [x for x in items if x.get(key) is not None]
    missing = [x for x in items if x.get(key) is None]

    if key in {"code", "name", "industry"}:
        present = sorted(present, key=lambda x: str(x.get(key) or ""), reverse=reverse)
    else:
        present = sorted(present, key=lambda x: float(_to_float(x.get(key)) or 0.0), reverse=reverse)
    return present + missing


def _period_to_days(period: str) -> int:
    key = str(period or "1y").lower().strip()
    mapping = {"1y": 365, "3y": 365 * 3, "5y": 365 * 5}
    return mapping.get(key, 365)


def _normalize_adjust(adjust: str) -> str:
    key = str(adjust or "qfq").lower().strip()
    if key in {"qfq", "hfq", "none", ""}:
        return key
    return "qfq"


def _calc_return_pct(start_price: float | None, end_price: float | None) -> float | None:
    if start_price is None or end_price is None or start_price == 0:
        return None
    return (end_price / start_price - 1.0) * 100.0


def _missing_metric_fields(metrics: dict[str, Any]) -> list[str]:
    field_labels = {
        "price": "最新价",
        "pe": "PE",
        "pb": "PB",
        "revenue": "营收",
        "net_profit": "净利润",
        "roe": "ROE",
        "gross_margin": "毛利率",
        "debt_ratio": "资产负债率",
        "revenue_yoy": "营收增速",
        "profit_yoy": "净利增速",
    }
    out: list[str] = []
    for key, label in field_labels.items():
        if metrics.get(key) is None:
            out.append(label)
    return out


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
        self._balance_cache: dict[str, list[dict[str, Any]]] = {}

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

    def _financial_row_to_metrics(self, row: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {
            "report_date": row.get("报告期"),
        }
        for dst, candidates in _FIN_FIELD_CANDIDATES.items():
            out[dst] = _first_non_null_number(row, candidates)

        if out.get("total_assets") is None:
            ca = out.get("current_assets")
            nca = out.get("non_current_assets")
            if ca is not None and nca is not None:
                out["total_assets"] = ca + nca

        if out.get("total_liabilities") is None:
            cl = out.get("current_liabilities")
            ncl = out.get("non_current_liabilities")
            if cl is not None and ncl is not None:
                out["total_liabilities"] = cl + ncl

        if out.get("equity") is None and out.get("total_assets") is not None and out.get("total_liabilities") is not None:
            out["equity"] = out["total_assets"] - out["total_liabilities"]

        return out

    def _financial_rows(self, code6: str, limit: int = 12) -> list[dict[str, Any]]:
        df = self._ak_financial_df(code6)
        if df is None or df.empty:
            return []
        rows = [self._financial_row_to_metrics(r.to_dict()) for _, r in df.tail(limit).iterrows()]
        return rows

    def _ak_balance_rows(self, code6: str, limit: int = 20) -> list[dict[str, Any]]:
        if code6 in self._balance_cache:
            return self._balance_cache[code6][:limit]
        if ak is None:
            return []
        symbol = f"SH{code6}" if code6.startswith(("5", "6", "9")) else f"SZ{code6}"
        try:
            df = ak.stock_balance_sheet_by_report_em(symbol=symbol)
            if df is None or df.empty:
                return []
            out: list[dict[str, Any]] = []
            for _, row in df.head(limit).iterrows():
                out.append(
                    {
                        "report_date": str(row.get("REPORT_DATE")).split(" ", 1)[0],
                        "current_assets": _to_float(row.get("TOTAL_CURRENT_ASSETS")),
                        "non_current_assets": _to_float(row.get("TOTAL_NONCURRENT_ASSETS")),
                        "total_assets": _to_float(row.get("TOTAL_ASSETS")),
                        "current_liabilities": _to_float(row.get("TOTAL_CURRENT_LIAB")),
                        "non_current_liabilities": _to_float(row.get("TOTAL_NONCURRENT_LIAB")),
                        "total_liabilities": _to_float(row.get("TOTAL_LIABILITIES")),
                        "equity": _to_float(row.get("TOTAL_EQUITY")),
                    }
                )
            self._balance_cache[code6] = out
            return out
        except Exception:
            return []

    def _matrix_rows(self, code6: str, limit: int = 12) -> list[dict[str, Any]]:
        fin_rows = self._financial_rows(code6, limit=max(limit * 2, 12))
        bal_rows = self._ak_balance_rows(code6, limit=max(limit * 2, 12))

        merged: dict[str, dict[str, Any]] = {}
        for row in fin_rows:
            key = str(row.get("report_date") or "")
            if not key:
                continue
            merged[key] = dict(row)
        for row in bal_rows:
            key = str(row.get("report_date") or "")
            if not key:
                continue
            base = merged.get(key, {"report_date": key})
            base.update({k: v for k, v in row.items() if k != "report_date" and v is not None})
            merged[key] = base

        rows = sorted(merged.values(), key=lambda x: str(x.get("report_date") or ""), reverse=True)
        return rows[:limit]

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

    def _ak_price_history(self, code6: str, *, start: str, end: str, adjust: str) -> list[dict[str, Any]]:
        if ak is None:
            return []
        try:
            ak_adjust = "" if adjust in {"none", ""} else adjust
            df = ak.stock_zh_a_hist(symbol=code6, period="daily", start_date=start, end_date=end, adjust=ak_adjust)
            if df is None or df.empty:
                return []
            out: list[dict[str, Any]] = []
            for _, row in df.iterrows():
                out.append(
                    {
                        "date": str(row.get("日期")),
                        "open": _to_float(row.get("开盘")),
                        "high": _to_float(row.get("最高")),
                        "low": _to_float(row.get("最低")),
                        "close": _to_float(row.get("收盘")),
                        "volume": _to_float(row.get("成交量")),
                    }
                )
            return out
        except Exception:
            return []

    def _bs_price_history(self, code6: str, *, start: str, end: str, adjust: str) -> list[dict[str, Any]]:
        if bs is None:
            return []
        adjustflag = "3" if adjust == "hfq" else ("1" if adjust in {"none", ""} else "2")
        try:
            lg = bs.login()
            if lg.error_code != "0":
                return []
            rs = bs.query_history_k_data_plus(
                _bs_code(code6),
                "date,open,high,low,close,volume",
                start_date=start,
                end_date=end,
                frequency="d",
                adjustflag=adjustflag,
            )
            out: list[dict[str, Any]] = []
            while rs.error_code == "0" and rs.next():
                d, op, hi, lo, cl, vol = rs.get_row_data()
                out.append(
                    {
                        "date": d,
                        "open": _to_float(op),
                        "high": _to_float(hi),
                        "low": _to_float(lo),
                        "close": _to_float(cl),
                        "volume": _to_float(vol),
                    }
                )
            return out
        except Exception:
            return []
        finally:
            try:
                bs.logout()
            except Exception:
                pass

    def _ef_price_history(self, code6: str, *, start: str, end: str, adjust: str) -> list[dict[str, Any]]:
        if ef is None:
            return []
        fqt = 2 if adjust == "hfq" else (0 if adjust in {"none", ""} else 1)
        try:
            df = ef.stock.get_quote_history(code6, beg=start, end=end, klt=101, fqt=fqt, suppress_error=True)
            if df is None or getattr(df, "empty", True):
                return []
            out: list[dict[str, Any]] = []
            for _, row in df.iterrows():
                out.append(
                    {
                        "date": str(row.get("日期")),
                        "open": _to_float(row.get("开盘")),
                        "high": _to_float(row.get("最高")),
                        "low": _to_float(row.get("最低")),
                        "close": _to_float(row.get("收盘")),
                        "volume": _to_float(row.get("成交量")),
                    }
                )
            return out
        except Exception:
            return []

    def price_history(self, code: str, *, period: str = "1y", adjust: str = "qfq") -> dict[str, Any]:
        c6 = _code6(code)
        tscode = _ts_code(c6)
        period_key = str(period or "1y").lower()
        days = _period_to_days(period_key)
        adjust = _normalize_adjust(adjust)
        start_dt = date.today() - timedelta(days=days)
        start_ak = start_dt.strftime("%Y%m%d")
        start_bs = start_dt.strftime("%Y-%m-%d")
        end_ak = date.today().strftime("%Y%m%d")
        end_bs = date.today().strftime("%Y-%m-%d")

        items = self._ak_price_history(c6, start=start_ak, end=end_ak, adjust=adjust)
        source = "akshare" if items else None
        if not items:
            items = self._bs_price_history(c6, start=start_bs, end=end_bs, adjust=adjust)
            source = "baostock" if items else None
        if not items:
            items = self._ef_price_history(c6, start=start_ak, end=end_ak, adjust=adjust)
            source = "efinance" if items else None

        start_price = items[0].get("close") if items else None
        end_price = items[-1].get("close") if items else None
        return_pct = _calc_return_pct(start_price, end_price)

        return {
            "code": tscode,
            "period": period_key,
            "adjust": adjust,
            "source": source,
            "count": len(items),
            "start_date": (items[0].get("date") if items else None),
            "end_date": (items[-1].get("date") if items else None),
            "start_price": start_price,
            "end_price": end_price,
            "return_pct": return_pct,
            "items": items,
            "missing_hint": (
                "价格数据缺失：该区间在 akshare/baostock/efinance 均未返回有效日线。"
                if not items
                else "价格数据完整"
            ),
        }

    def _build_company(self, code: str) -> dict[str, Any]:
        c6 = _code6(code)
        tscode = _ts_code(c6)
        info_row = next((x for x in _stock_name_index() if x["code"] == c6), None)
        ind = self._ak_individual_info(c6)
        fin = self._ak_financial_latest(c6)

        profile_source = "akshare" if ind else ("baostock" if info_row else None)
        finance_source = "akshare" if fin else None

        latest_price, trade_date = self._ak_latest_price(c6)
        price_source = "akshare" if latest_price is not None else None
        if latest_price is None:
            latest_price, trade_date = self._bs_latest_price(c6)
            if latest_price is not None:
                price_source = "baostock"
        if latest_price is None:
            quick_prices = self._ef_price_history(
                c6,
                start=(date.today() - timedelta(days=60)).strftime("%Y%m%d"),
                end=date.today().strftime("%Y%m%d"),
                adjust="qfq",
            )
            if quick_prices:
                latest = quick_prices[-1]
                latest_price = latest.get("close")
                trade_date = latest.get("date")
                price_source = "efinance"

        fin_metrics = self._financial_row_to_metrics(fin)

        total_shares = _to_float(ind.get("总股本"))
        total_mv = _to_float(ind.get("总市值"))
        circ_mv = _to_float(ind.get("流通市值"))
        eps = _to_float(fin.get("基本每股收益"))
        bvps = _to_float(fin.get("每股净资产"))
        revenue = fin_metrics.get("revenue")
        net_profit = fin_metrics.get("net_profit")
        ocf_per_share = fin_metrics.get("operating_cf_per_share")
        roe = fin_metrics.get("roe")
        gross_margin = fin_metrics.get("gross_margin")
        debt_ratio = fin_metrics.get("debt_ratio")
        revenue_yoy = fin_metrics.get("revenue_yoy")
        profit_yoy = fin_metrics.get("profit_yoy")
        current_ratio = fin_metrics.get("current_ratio")
        quick_ratio = fin_metrics.get("quick_ratio")
        dividend_yield = _to_float(ind.get("股息率"))

        if total_mv is None and latest_price and total_shares:
            total_mv = latest_price * total_shares
        pe = latest_price / eps if latest_price and eps and eps > 0 else None
        pb = latest_price / bvps if latest_price and bvps and bvps > 0 else None
        ps = total_mv / revenue if total_mv and revenue and revenue > 0 else None
        ocf_total = (ocf_per_share * total_shares) if ocf_per_share and total_shares else None

        metrics = {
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
            "current_assets": fin_metrics.get("current_assets"),
            "non_current_assets": fin_metrics.get("non_current_assets"),
            "total_assets": fin_metrics.get("total_assets"),
            "current_liabilities": fin_metrics.get("current_liabilities"),
            "non_current_liabilities": fin_metrics.get("non_current_liabilities"),
            "total_liabilities": fin_metrics.get("total_liabilities"),
            "equity": fin_metrics.get("equity"),
            "report_date": fin_metrics.get("report_date") or fin.get("报告期"),
        }

        labels = {
            "valuation": _valuation_band(pe, pb, ps),
            "quality": _quality_band(roe, gross_margin, debt_ratio),
            "growth": _growth_band(revenue_yoy, profit_yoy),
        }

        missing_fields = _missing_metric_fields(metrics)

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
            "metrics": metrics,
            "labels": labels,
            "meta": {
                "sources": {
                    "price": price_source,
                    "finance": finance_source,
                    "profile": profile_source,
                },
                "source_candidates": ["akshare", "baostock", "efinance"],
                "dates": {
                    "price_date": trade_date,
                    "report_date": fin.get("报告期"),
                },
                "missing_fields": missing_fields,
                "missing_hint": (
                    "关键字段缺失：" + "、".join(missing_fields)
                    if missing_fields
                    else "关键字段完整"
                ),
                "notes": [
                    "财务字段依赖公开财报披露与接口可用性，缺失值通常是未披露或源接口无返回。",
                    "价格字段优先 akshare，其次 baostock，最后 efinance 兜底。",
                ],
            },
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
            meta = item.get("meta", {})
            meta_sources = meta.get("sources", {})
            meta_dates = meta.get("dates", {})
            missing_fields = meta.get("missing_fields", [])
            result.append(
                {
                    "code": item.get("code"),
                    "name": item.get("info", {}).get("name"),
                    "industry": item.get("info", {}).get("industry"),
                    **item.get("metrics", {}),
                    **{f'label_{k}': v for k, v in item.get('labels', {}).items()},
                    "price_source": meta_sources.get("price"),
                    "finance_source": meta_sources.get("finance"),
                    "profile_source": meta_sources.get("profile"),
                    "price_date": meta_dates.get("price_date"),
                    "report_date": meta_dates.get("report_date"),
                    "missing_fields": missing_fields,
                    "missing_hint": (
                        "缺失：" + "、".join(missing_fields)
                        if missing_fields
                        else "关键字段完整"
                    ),
                }
            )
        return result

    def analysis_templates(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for key, cfg in _ANALYSIS_TEMPLATES.items():
            out.append({"id": key, "name": cfg["name"], "columns": cfg["columns"]})
        return out

    def financial_matrix(self, code: str, *, limit: int = 12) -> dict[str, Any]:
        c6 = _code6(code)
        tscode = _ts_code(c6)
        rows = self._matrix_rows(c6, limit=limit)
        missing_rows = [r.get("report_date") for r in rows if any(r.get(col) is None for col in ["revenue", "net_profit", "roe", "gross_margin", "debt_ratio"])]
        return {
            "code": tscode,
            "source": "akshare(financial_abstract+balance_sheet)",
            "items": rows,
            "count": len(rows),
            "missing_hint": (
                "部分报告期关键指标缺失：" + "、".join([str(x) for x in missing_rows if x])
                if missing_rows
                else "关键指标完整"
            ),
        }

    def company_structure(self, code: str, *, report_date: str | None = None) -> dict[str, Any]:
        c6 = _code6(code)
        tscode = _ts_code(c6)
        rows = self._ak_balance_rows(c6, limit=20)
        source = "akshare.balance_sheet"
        if not rows:
            rows = self._financial_rows(c6, limit=20)
            source = "akshare.financial_abstract"
        if not rows:
            return {
                "code": tscode,
                "report_date": report_date,
                "source": source,
                "asset_items": [],
                "liability_equity_items": [],
                "missing_hint": "暂无结构分析数据",
            }

        selected = None
        if report_date:
            selected = next((x for x in rows if str(x.get("report_date")) == str(report_date)), None)
        if selected is None:
            selected = rows[0] if source == "akshare.balance_sheet" else rows[-1]

        asset_pairs = [
            ("流动资产", selected.get("current_assets")),
            ("非流动资产", selected.get("non_current_assets")),
        ]
        liab_equity_pairs = [
            ("流动负债", selected.get("current_liabilities")),
            ("非流动负债", selected.get("non_current_liabilities")),
            ("股东权益", selected.get("equity")),
        ]

        def _build_share_items(pairs: list[tuple[str, float | None]]) -> list[dict[str, Any]]:
            total = sum([float(v) for _, v in pairs if v is not None])
            out: list[dict[str, Any]] = []
            for name, value in pairs:
                share = (float(value) / total * 100.0) if (value is not None and total > 0) else None
                out.append({"name": name, "value": value, "share_pct": share})
            return out

        asset_items = _build_share_items(asset_pairs)
        liab_equity_items = _build_share_items(liab_equity_pairs)

        missing = [name for name, value in (asset_pairs + liab_equity_pairs) if value is None]
        return {
            "code": tscode,
            "report_date": selected.get("report_date"),
            "source": source,
            "asset_items": asset_items,
            "liability_equity_items": liab_equity_items,
            "missing_fields": missing,
            "missing_hint": (
                "结构字段缺失：" + "、".join(missing)
                if missing
                else "结构字段完整"
            ),
        }

    def analysis_template_matrix(self, code: str, *, template_id: str, limit: int = 12) -> dict[str, Any]:
        cfg = _ANALYSIS_TEMPLATES.get(template_id)
        if not cfg:
            return {
                "code": _ts_code(code),
                "template": None,
                "items": [],
                "missing_hint": "模板不存在",
            }
        matrix = self.financial_matrix(code, limit=limit)
        cols = cfg["columns"]
        items: list[dict[str, Any]] = []
        missing_rows: list[str] = []
        for row in matrix.get("items", []):
            item = {"report_date": row.get("report_date")}
            for col in cols:
                item[col] = row.get(col)
            if any(item.get(col) is None for col in cols):
                missing_rows.append(str(item.get("report_date") or ""))
            items.append(item)

        return {
            "code": matrix.get("code"),
            "template": {"id": template_id, "name": cfg["name"], "columns": cols},
            "source": matrix.get("source"),
            "items": items,
            "count": len(items),
            "missing_hint": (
                "模板矩阵存在缺失期：" + "、".join([x for x in missing_rows if x])
                if missing_rows
                else "模板矩阵完整"
            ),
        }

    def list_industries(self) -> list[str]:
        names = {str(x.get("industry") or "").strip() for x in _stock_name_index()}
        return sorted([x for x in names if x])

    def _industry_codes(self, industry: str | None = None) -> list[str]:
        rows = _stock_name_index()
        if industry:
            rows = [x for x in rows if x.get("industry") == industry]
        return [x["ts_code"] for x in rows if x.get("ts_code")]

    def screener(
        self,
        *,
        industry: str | None = None,
        sample_limit: int = 80,
        result_limit: int = 50,
        pe_min: float | None = None,
        pe_max: float | None = None,
        pb_min: float | None = None,
        pb_max: float | None = None,
        roe_min: float | None = None,
        roe_max: float | None = None,
        gross_margin_min: float | None = None,
        gross_margin_max: float | None = None,
        debt_ratio_min: float | None = None,
        debt_ratio_max: float | None = None,
        revenue_yoy_min: float | None = None,
        revenue_yoy_max: float | None = None,
        profit_yoy_min: float | None = None,
        profit_yoy_max: float | None = None,
        sort_by: str = "pe",
        sort_dir: str = "asc",
    ) -> dict[str, Any]:
        candidate_codes = self._industry_codes(industry)
        total_candidates = len(candidate_codes)
        if sample_limit > 0:
            candidate_codes = candidate_codes[:sample_limit]

        items = self.compare(candidate_codes)
        filtered: list[dict[str, Any]] = []
        for item in items:
            if pe_min is not None or pe_max is not None:
                if not _in_range(item.get("pe"), pe_min, pe_max):
                    continue
            if pb_min is not None or pb_max is not None:
                if not _in_range(item.get("pb"), pb_min, pb_max):
                    continue
            if roe_min is not None or roe_max is not None:
                if not _in_range(item.get("roe"), roe_min, roe_max):
                    continue
            if gross_margin_min is not None or gross_margin_max is not None:
                if not _in_range(item.get("gross_margin"), gross_margin_min, gross_margin_max):
                    continue
            if debt_ratio_min is not None or debt_ratio_max is not None:
                if not _in_range(item.get("debt_ratio"), debt_ratio_min, debt_ratio_max):
                    continue
            if revenue_yoy_min is not None or revenue_yoy_max is not None:
                if not _in_range(item.get("revenue_yoy"), revenue_yoy_min, revenue_yoy_max):
                    continue
            if profit_yoy_min is not None or profit_yoy_max is not None:
                if not _in_range(item.get("profit_yoy"), profit_yoy_min, profit_yoy_max):
                    continue
            filtered.append(item)

        ordered = _sort_rows(filtered, sort_by=sort_by, sort_dir=sort_dir)
        if result_limit > 0:
            ordered = ordered[:result_limit]

        return {
            "industry": industry,
            "scanned": len(items),
            "candidate_total": total_candidates,
            "matched": len(filtered),
            "sort": {"by": sort_by, "dir": sort_dir},
            "items": ordered,
        }

    def industry_ranking(
        self,
        *,
        industry: str,
        sample_limit: int = 120,
        result_limit: int = 50,
        sort_by: str = "roe",
        sort_dir: str = "desc",
    ) -> dict[str, Any]:
        industry = str(industry or "").strip()
        if not industry:
            return {"industry": None, "scanned": 0, "items": [], "sort": {"by": sort_by, "dir": sort_dir}}

        codes = self._industry_codes(industry)
        if sample_limit > 0:
            codes = codes[:sample_limit]
        items = self.compare(codes)
        ordered = _sort_rows(items, sort_by=sort_by, sort_dir=sort_dir)
        if result_limit > 0:
            ordered = ordered[:result_limit]

        ranked: list[dict[str, Any]] = []
        for idx, item in enumerate(ordered, 1):
            row = dict(item)
            row["rank"] = idx
            ranked.append(row)

        return {
            "industry": industry,
            "scanned": len(items),
            "sort": {"by": sort_by, "dir": sort_dir},
            "items": ranked,
        }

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
        rows = self._financial_rows(c6, limit=limit)
        out = [
            {
                "report_date": r.get("report_date"),
                "revenue": r.get("revenue"),
                "net_profit": r.get("net_profit"),
                "roe": r.get("roe"),
                "gross_margin": r.get("gross_margin"),
                "debt_ratio": r.get("debt_ratio"),
                "operating_cf_per_share": r.get("operating_cf_per_share"),
            }
            for r in rows
        ]
        return {"items": out, "source": "akshare"}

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

    def export_structure_csv(self, code: str, report_date: str | None = None) -> str:
        payload = self.company_structure(code, report_date=report_date)
        rows: list[dict[str, Any]] = []
        for item in payload.get("asset_items", []):
            rows.append({"section": "资产", "name": item.get("name"), "value": item.get("value"), "share_pct": item.get("share_pct")})
        for item in payload.get("liability_equity_items", []):
            rows.append({"section": "负债与权益", "name": item.get("name"), "value": item.get("value"), "share_pct": item.get("share_pct")})

        fields = ["section", "name", "value", "share_pct"]
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
        return buf.getvalue()

    def export_analysis_template_csv(self, code: str, template_id: str, limit: int = 12) -> str:
        payload = self.analysis_template_matrix(code, template_id=template_id, limit=limit)
        template = payload.get("template") or {}
        cols = template.get("columns") or []
        fields = ["report_date", *cols]
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fields)
        writer.writeheader()
        for item in payload.get("items", []):
            writer.writerow({k: item.get(k) for k in fields})
        return buf.getvalue()
