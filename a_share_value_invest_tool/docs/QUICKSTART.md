# Quick Start

## 1. 进入项目目录

```bash
cd /root/.openclaw/workspace/a_share_value_invest_tool
```

## 2. 启动后端

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m uvicorn app.main:app --reload --port 8000
```

如果系统环境已经装好了依赖，也可以直接：

```bash
cd backend
python3 -m uvicorn app.main:app --reload --port 8000
```

## 3. 启动前端

```bash
cd /root/.openclaw/workspace/a_share_value_invest_tool/frontend
python3 -m http.server 5173
```

## 4. 打开页面

- 前端：<http://127.0.0.1:5173>
- 后端：<http://127.0.0.1:8000>
- 健康检查：<http://127.0.0.1:8000/api/health>

## 5. 第一轮演示建议

### 个股总览
1. 搜索 `600519` 或 `贵州茅台`
2. 点击“查询公司”
3. 查看：
   - 基本信息
   - 标签（估值 / 质量 / 成长）
   - 指标卡片
   - 价格表现
   - 行业位置
   - 数据源 / 日期 / 缺失提示

### 同类公司横向对比
1. 输入：`600519.SH,000858.SZ,601318.SH`
2. 点击“手动对比”
3. 查看：
   - 估值对比
   - 盈利能力对比
   - 成长能力对比
   - 行业字段
4. 点击“导出 CSV”

### 选股筛选器
1. 设置筛选条件，例如：
   - PE < 25
   - ROE > 15
   - 资产负债率 < 60
2. 执行筛选
3. 查看结果排序与数据源标识

### 行业看板
1. 选择一个行业，例如白酒
2. 切换排序字段，例如 ROE / PE / 净利润
3. 查看排名结果

### 结构分析与模板分析
1. 在单公司页查看结构分析
2. 选择模板（如 `value_quality_growth`）
3. 查看多维矩阵
4. 导出 CSV

## 6. 当前数据源

- 主源：`akshare`
- 备源 1：`baostock`
- 备源 2：`efinance`

## 7. 当前已实现能力

- 搜索（代码 / 名称 / 行业）
- 个股总览
- 多股横向对比
- 同行业自动 peers
- 财务趋势
- 价格历史（1Y / 3Y / 5Y）
- 行业概览与行业排名
- 选股筛选器
- 结构分析
- 模板化分析入口
- 观察池
- CSV 导出
- 数据可信度表达

## 8. 当前仍在继续补齐的能力

- 历史估值分位 / 估值带
- 分红 / 股东回报
- 更完整的 merge 联合分析
- PNG / XLSX 图表级导出
- 类别驱动批量分析
- raw 更新 / 清理 / 日志面板
