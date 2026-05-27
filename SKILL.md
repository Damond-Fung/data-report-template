---
name: data-report-template
description: "标准化数据分析报告生成工具。支持销售分析、用户行为分析、运营周报/月报。当用户需要生成数据分析报告、销售报告、用户分析报告、运营周报月报时触发。触发词：数据分析报告、销售分析、用户分析、运营报告、周报、月报。"
---

# 数据分析报告模板

## 工作流程

```
确定报告类型 → 数据获取 → 数据清洗 → 数据分析 → 报告生成 → 交付
```

**决策点**：
- 数据量 < 100 行 → 提示数据不足
- 用户只要图表 → 跳过报告生成
- 数据质量差 → 增加质量警告章节

## 报告类型选择

| 类型 | 关键词 | 分析维度 | 参考文件 |
|------|--------|----------|----------|
| 销售分析 | 销售、营收、GMV | 趋势、品类、区域、客户 | `report-structure.md` §销售 |
| 用户行为 | DAU、MAU、留存 | 活跃度、留存、漏斗、时段 | `report-structure.md` §用户 |
| 运营报告 | 周报、月报、KPI | 核心指标、环比、趋势 | `report-structure.md` §运营 |

## 数据获取与清洗

**脚本**：`scripts/data_loader.py`

```bash
python scripts/data_loader.py data.csv --report-type sales --output cleaned.csv
```

**清洗策略**（详见 `data-pipeline.md`）：
- 缺失 < 5%：删除行
- 缺失 5%-50%：数值填中位数，分类填众数
- 缺失 > 50%：删除列

## 数据分析

**脚本**：`scripts/data_analyzer.py`

```bash
# 销售分析
python scripts/data_analyzer.py sales.csv --type sales \
  -d date -v amount -c category -r region \
  -o ./charts --output-json analysis.json

# 用户行为分析
python scripts/data_analyzer.py users.csv --type user \
  -d date -u user_id -o ./charts --output-json analysis.json
```

**输出**：`analysis.json` 包含 KPI、章节分析、图表路径。

**脚本未覆盖？** 直接用 pandas 实现，参考 `data-pipeline.md` 指标公式。

## 报告生成

**方式一：report_builder.py（推荐）**

```bash
# 创建配置后生成报告
python scripts/report_builder.py --config config.json --output report.docx
```

**方式二：docx Skill**

```python
from docx import Document
from docx.shared import Inches, Pt, RGBColor

doc = Document()
title = doc.add_paragraph()
run = title.add_run("销售数据分析报告")
run.font.size = Pt(28)
run.font.color.rgb = RGBColor(37, 99, 235)  # 主色

doc.add_picture('charts/trend.png', width=Inches(5.5))
doc.save('report.docx')
```

**视觉规范**：参考 `ui-design-spec.md`
- 主色：`#2563EB`（来自 `data_analyzer.py` CHART_COLORS）
- 成功：`#059669`，危险：`#DC2626`

## 参考文件

| 文件 | 内容 | 何时读取 |
|------|------|----------|
| `report-structure.md` | 报告结构、章节、指标公式 | 确定类型后 |
| `data-pipeline.md` | 清洗策略、分析指标 | 数据处理时 |
| `ui-design-spec.md` | 色彩、字体、图表规范 | 排版时 |
| `glossary.md` | 专业术语词典 | 撰写术语时 |

## 依赖

```
pandas>=1.5.0
matplotlib>=3.6.0
python-docx>=0.8.11
openpyxl>=3.0.0
```
