# API Reference

Base URL:

```text
http://127.0.0.1:8000
```

---

## Health

### `GET /api/health`

返回：

```json
{"ok": true}
```

---

## 搜索与行业

### `GET /api/search?q=关键词`

支持：
- 股票代码
- TS 代码
- 公司名称
- 行业关键字

示例：

```bash
curl 'http://127.0.0.1:8000/api/search?q=贵州茅台'
```

### `GET /api/industries`

返回当前可用的行业列表。

---

## 单公司

### `GET /api/company/{code}`

示例：

```bash
curl 'http://127.0.0.1:8000/api/company/600519.SH'
```

主要返回结构：
- `info`
- `metrics`
- `labels`
- `meta`（若当前实现已补齐）

### `GET /api/company/{code}/peers?limit=12`

返回同类公司列表。

### `GET /api/company/{code}/trend?limit=8`

返回最近若干报告期的财务趋势。

### `GET /api/company/{code}/industry-overview?limit=20`

返回：
- 行业中位数
- 行业排名
- 同行业样本

### `GET /api/company/{code}/price-history?period=1y&adjust=qfq`

参数：
- `period`：`1y | 3y | 5y`
- `adjust`：`qfq | hfq | none`

### `GET /api/company/{code}/structure?report_date=2024-12-31`

返回结构分析结果。

### `GET /api/company/{code}/structure/export?report_date=2024-12-31`

导出结构分析 CSV。

---

## 模板分析

### `GET /api/analysis/templates`

返回可用模板列表。

### `GET /api/company/{code}/analysis/template/{template_id}?limit=8`

返回模板分析矩阵。

### `GET /api/company/{code}/analysis/template/{template_id}/export?limit=8`

导出模板分析 CSV。

---

## 横向对比

### `GET /api/compare?codes=600519.SH,000858.SZ`

### `POST /api/compare`

请求体：

```json
{
  "codes": ["600519.SH", "000858.SZ", "601318.SH"]
}
```

### `GET /api/compare/export?codes=600519.SH,000858.SZ`

导出横向对比 CSV。

---

## 筛选器

### `GET /api/screener`

支持参数：
- `industry`
- `sample_limit`
- `result_limit`
- `sort_by`
- `sort_dir`
- `pe_min / pe_max`
- `pb_min / pb_max`
- `roe_min / roe_max`
- `gross_margin_min / gross_margin_max`
- `debt_ratio_min / debt_ratio_max`
- `revenue_yoy_min / revenue_yoy_max`
- `profit_yoy_min / profit_yoy_max`

示例：

```bash
curl 'http://127.0.0.1:8000/api/screener?industry=白酒&pe_max=25&roe_min=15&sort_by=roe&sort_dir=desc'
```

---

## 行业排名

### `GET /api/industry/ranking`

参数：
- `industry`
- `sample_limit`
- `result_limit`
- `sort_by`
- `sort_dir`

示例：

```bash
curl 'http://127.0.0.1:8000/api/industry/ranking?industry=白酒&sort_by=roe&sort_dir=desc'
```

---

## 返回值说明

当前接口返回以以下几类结构为主：

- `items`: 列表结果
- `info`: 公司基础信息
- `metrics`: 指标值
- `labels`: 估值 / 质量 / 成长标签
- `stats`: 行业统计值
- `ranks`: 排名信息

---

## 兼容性说明

当前 API 已进入可用阶段，但后续仍会继续扩展：
- 历史估值
- 分红 / 股东回报
- merge 分析
- 批量分析 run 模型

因此建议前端或外部调用方优先依赖现有字段名，不要假设字段集合已经封顶。
