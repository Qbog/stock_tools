from __future__ import annotations

from typing import Any

try:
    import tushare as ts
except Exception:  # pragma: no cover
    ts = None


class DataProvider:
    def __init__(self) -> None:
        self.pro = None
        if ts is not None:
            try:
                self.pro = ts.pro_api()
            except Exception:
                self.pro = None

    def search(self, keyword: str) -> list[dict[str, Any]]:
        if self.pro is None:
            return []
        try:
            df = self.pro.stock_basic(exchange="", list_status="L", fields="ts_code,symbol,name,area,industry,market")
            if keyword:
                kw = keyword.lower()
                df = df[
                    df["name"].str.lower().str.contains(kw, na=False)
                    | df["symbol"].str.lower().str.contains(kw, na=False)
                    | df["ts_code"].str.lower().str.contains(kw, na=False)
                ]
            return df.head(20).to_dict(orient="records")
        except Exception:
            return []

    def company(self, code: str) -> dict[str, Any]:
        if self.pro is None:
            return {"code": code, "metrics": {}}
        try:
            basic = self.pro.stock_basic(ts_code=code, fields="ts_code,symbol,name,area,industry,market,list_date")
            daily_basic = self.pro.daily_basic(ts_code=code, fields="ts_code,trade_date,pe,pb,ps,dv_ratio,total_mv,circ_mv")
            latest = daily_basic.iloc[0].to_dict() if not daily_basic.empty else {}
            info = basic.iloc[0].to_dict() if not basic.empty else {"ts_code": code}
            return {
                "code": code,
                "info": info,
                "metrics": {
                    "pe": latest.get("pe"),
                    "pb": latest.get("pb"),
                    "ps": latest.get("ps"),
                    "dv_ratio": latest.get("dv_ratio"),
                    "total_mv": latest.get("total_mv"),
                    "circ_mv": latest.get("circ_mv"),
                    "trade_date": latest.get("trade_date"),
                },
            }
        except Exception:
            return {"code": code, "metrics": {}}

    def compare(self, codes: list[str]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for code in codes:
            item = self.company(code)
            result.append(
                {
                    "code": code,
                    "name": item.get("info", {}).get("name"),
                    **item.get("metrics", {}),
                }
            )
        return result
