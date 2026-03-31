# A股价投分析工具

一个面向 A 股价值投资分析的 Web 工具雏形，当前已支持：
- 股票搜索（代码 / 名称 / 行业关键字）
- 单公司核心指标查看
- 多公司横向对比
- 基于行业分类的自动同类公司对比
- 最近 8 个报告期的财务趋势查看
- 对比表前端排序

## 当前数据源策略（免费开源库，多源备份）
- 主源：`akshare`
- 备源 1：`baostock`
- 备源 2：`efinance`（已预装，当前代码预留）

> 当前实现优先打通“能搜、能看、能比”的主路径；后续继续补行业看板、更多指标、趋势图、评分、筛选器等能力。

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
- `GET /api/company/600519.SH/peers`
- `GET /api/company/600519.SH/trend`
- `POST /api/compare`

## 下一步建议
- 增加更多估值 / 分红 / 质量指标
- 增加行业看板与自动排名页
- 增加趋势图可视化
- 增加观察池 / 分组 / 导出
- 增加筛选器与评分系统
