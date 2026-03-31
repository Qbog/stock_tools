# A股价投分析工具（最小可运行骨架）

## 启动

### 1) 启动后端
```bash
cd /root/.openclaw/workspace/a_share_value_invest_tool/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2) 启动前端
```bash
cd /root/.openclaw/workspace/a_share_value_invest_tool/frontend
python3 -m http.server 5173
```

浏览器打开：`http://127.0.0.1:5173`

## 已实现 API
- `GET /api/search?q=...`
- `GET /api/company/{code}`
- `GET /api/compare?codes=600519.SH,000858.SZ`

## 数据源
- tushare（免费开源 Python 库）

> 说明：若本机未配置 tushare token，接口将返回空数据结构，但后端/前端链路可启动并跑通。
