# A股价投分析工具

一个面向 **A 股价值投资分析** 的本地 Web 工具，目标不是只做“股票查询页”，而是逐步演进为一个兼具：

- 个股研究
- 同类横向对比
- 行业观察
- 筛选器
- 结构分析
- 模板分析
- 旧分析台能力迁移

的综合分析工作台。

---

## 当前能力

当前版本已经支持：

- 股票搜索（代码 / 名称 / 行业关键字）
- 个股总览（基本信息 / 标签 / 指标卡片 / 价格表现 / 行业位置）
- 多公司横向对比（前端排序 + CSV 导出）
- 基于行业分类的自动同类公司对比
- 最近 8 个报告期的财务趋势查看
- 价格历史（1Y / 3Y / 5Y，支持 `qfq / hfq / none`）
- 行业概览（中位数 + 行业内排名）
- 行业排名看板（多指标切换排序）
- 观察池（本地存储）
- 选股筛选器（组合条件）
- 数据可信度表达（数据源、报价日期、财报日期、缺失字段提示）
- 结构分析（资产结构 / 负债与权益结构）
- 模板化分析入口（多维矩阵，支持 CSV 导出）

---

## 当前数据源策略（免费开源库，多源备份）

- 主源：`akshare`
- 备源 1：`baostock`
- 备源 2：`efinance`（当前已预装并预留）

设计目标：
- 尽量免费
- 尽量多源备份
- 尽量能表达“数据来自哪里、更新到何时、缺了什么”

---

## 快速开始

### 后端

```bash
cd /root/.openclaw/workspace/a_share_value_invest_tool/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m uvicorn app.main:app --reload --port 8000
```

### 前端

```bash
cd /root/.openclaw/workspace/a_share_value_invest_tool/frontend
python3 -m http.server 5173
```

打开：

- 前端：<http://127.0.0.1:5173>
- 后端：<http://127.0.0.1:8000>
- 健康检查：<http://127.0.0.1:8000/api/health>

---

## 已实现 API

### 通用
- `GET /api/health`
- `GET /api/search?q=贵州茅台`
- `GET /api/industries`

### 公司与对比
- `GET /api/company/600519.SH`
- `GET /api/company/600519.SH/peers?limit=12`
- `GET /api/company/600519.SH/trend?limit=8`
- `GET /api/company/600519.SH/industry-overview?limit=20`
- `GET /api/company/600519.SH/price-history?period=1y&adjust=qfq`
- `GET /api/company/600519.SH/structure?report_date=2024-12-31`
- `GET /api/company/600519.SH/structure/export?report_date=2024-12-31`
- `GET /api/analysis/templates`
- `GET /api/company/600519.SH/analysis/template/value_quality_growth?limit=8`
- `GET /api/company/600519.SH/analysis/template/value_quality_growth/export?limit=8`
- `GET /api/compare?codes=600519.SH,000858.SZ`
- `POST /api/compare`
- `GET /api/compare/export?codes=600519.SH,000858.SZ`

### 选股筛选器
- `GET /api/screener`

### 行业排名看板
- `GET /api/industry/ranking?industry=白酒&sort_by=roe&sort_dir=desc`

---

## 前端演示路径

1. 在搜索区查一只股票（如 `600519`）并点击“查询公司”
2. 在个股总览里查看：
   - 指标卡片
   - 数据源 / 日期 / 缺失字段提示
   - 价格表现（1Y / 3Y / 5Y）
   - 行业概览
   - 结构分析
3. 在横向对比区输入多个股票代码，查看多公司比较并导出 CSV
4. 在筛选器里设置组合条件，执行筛选
5. 在行业看板里选择行业并切换排序字段
6. 在模板分析区选择模板并导出矩阵结果

---

## 与旧程序的关系

本项目不是孤立的新工具，而是正在逐步承接旧项目：

- `a_share_finreport_fetcher`
- `finreport_web`

旧程序强调：
- 类别驱动批量分析
- 趋势 / 结构 / 同业 / 合并 四类分析
- 模板驱动
- raw 生命周期维护
- PNG + Excel 输出
- run 级分析快照

当前新项目已经承接了其中的一部分分析能力，但还没有完全覆盖旧分析台能力。详细见：

- [`docs/OLD_SYSTEM_PARITY.md`](docs/OLD_SYSTEM_PARITY.md)

---

## 文档目录

- [Quick Start](docs/QUICKSTART.md)
- [API Reference](docs/API.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Old System Parity](docs/OLD_SYSTEM_PARITY.md)

---

## 当前仍在持续补齐的能力

重点未完成项包括：

- 历史估值分位 / 估值带
- 分红 / 股东回报
- merge 合并分析（财务 + 股价 / 指数 / 商品）
- PNG / XLSX 图表级导出
- 类别 / 分组驱动的批量分析
- run 结果快照体系
- raw 更新 / 清理 / 日志工作台
- 更完整模板体系

---

## 适合谁用

适合：
- 想做 A 股价值投资分析的人
- 想看单公司与同类公司横向比较的人
- 想看行业位置、筛选结果、结构分析的人
- 想把旧分析台能力迁移到新研究工具中的用户

---

## 当前状态

这个项目已经不是 demo，但也还没到最终完成版。

更准确地说：
- **已经可运行、可演示、可扩展**
- **正在从原型工具继续向完整分析工作台演进**
