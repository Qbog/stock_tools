# A股价投分析工具

一个面向 A 股价值投资分析的 Web 工具雏形，支持：
- 股票搜索
- 单公司核心指标查看
- 多公司横向对比

## 当前数据源策略（免费开源库）
- 主源：`akshare`
- 备源1：`baostock`
- 备源2：`efinance`

> 当前实现优先打通“能搜、能看、能比”的主路径；后续再继续扩展行业看板、趋势图、评分、筛选器等能力。

## 启动方式

### 后端
```bash
cd /root/.openclaw/workspace/a_share_value_invest_tool/backend
python3 -m uvicorn app.main:app --reload --port 8000
```

### 前端
```bash
cd /root/.openclaw/workspace/a_share_value_invest_tool/frontend
python3 -m http.server 5173
```

浏览器打开：
- `http://127.0.0.1:5173`

## 已实现 API
- `GET /api/health`
- `GET /api/search?q=贵州茅台`
- `GET /api/company/600519.SH`
- `POST /api/compare`

## 下一步建议
- 加入行业/同类公司自动拉取
- 增加历史趋势图（营收/利润/ROE/股价）
- 增加更多估值与质量指标
- 增加导出与观察池
