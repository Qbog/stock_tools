from __future__ import annotations

import re
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

import pandas as pd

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
    if value is None:
        return None
    if value is False:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text or text.lower() in {"none", "nan", "false", "null", "--"}:
        return None
    mult = 1.0
    if text.endswith("%"):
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
        return float(text) * mult
    except Exception:
        return None


@lru_cache(maxsize=1)
def _stock_name_index() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    if bs is not None:
        try:
            lg = bs.login()
            if lg.error_code == "0":
                today = date.today()
                for delta in range(0, 15):
                    day = (today - timedelta(days=delta)).strftime("%Y-%m-%d")
                    rs = bs.query_all_stock(day=day)
                    data: list[list[str]] = []
                    while rs.error_code == "0" and rs.next():
                        data.append(rs.get_row_data())
                    if len(data) < 1000:
                        continue
                    for code, trade_status, name in data:
                        if trade_status != "1":
                            continue
                        if not _STOCK_CODE_RE.match(code):
                            continue
                        c6 = _code6(code)
                        rows.append(
                            {
                                "code": c6,
                                "ts_code": _ts_code(c6),
                                "name": name,
                                "market": code.split(".", 1)[0].upper(),
                            }
                        )
                    if rows:
                        break
        except Exception:
            pass
        finally:
            try:
                bs.logout()
            except Exception:
                pass

    dedup: dict[str, dict[str, Any]] = {}
    for row in rows:
        dedup[row["code"]] = row
    return sorted(dedup.values(), key=lambda x: x["code"])


class DataProvider:
    def search(self, keyword: str) -> list[dict[str, Any]]:
        kw = str(keyword or "").strip().lower()
        items = _stock_name_index()
        if not kw:
            return items[:20]
        out = [
            item
            for item in items
            if kw in item["code"].lower() or kw in item["ts_code"].lower() or kw in str(item["name"] or "").lower()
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

    def _ak_financial_latest(self, code6: str) -> dict[str, Any]:
        if ak is None:
            return {}
        try:
            df = ak.stock_financial_abstract_ths(symbol=code6, indicator="按报告期")
            if df is None or df.empty:
                return {}
            row = df.iloc[-1].to_dict()
            return row
        except Exception:
            return {}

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

    def company(self, code: str) -> dict[str, Any]:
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

        pe = latest_price / eps if latest_price and eps and eps > 0 else None
        pb = latest_price / bvps if latest_price and bvps and bvps > 0 else None
        ps = total_mv / revenue if total_mv and revenue and revenue > 0 else None
        ocf_total = (ocf_per_share * total_shares) if ocf_per_share and total_shares else None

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
        }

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
                }
            )
        return result
