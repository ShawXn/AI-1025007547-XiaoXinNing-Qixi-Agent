# coursework-1025007547

人工智能导论｜1025007547｜肖芯柠

## 项目名称：企析经营问数决策智能体

> 状态：第 13 天，设计说明书完稿与 Word/PDF 阶段。

本仓库按真实开发过程逐日提交。项目目标是面向中小零售企业，完成一个可运行的经营问数决策智能体。系统将自然语言经营问题转换为只读 SQL，返回图表、指标口径、执行轨迹和分析建议。

## 当前阶段

- 已确定选题：企业数据分析决策智能体。
- 已明确目标用户、核心痛点和验收标准。
- 已完成匿名零售数据库结构、生成脚本和完整性检查。
- 已完成SQLite只读访问、数据字典和输入/SQL安全校验。
- 已完成时间、维度、指标、Top-N和澄清槽位解析。
- 已完成排名、汇总、趋势、毛利、库存和客户分析SQL模板。
- 已完成安全、澄清、执行、结果校验、解释与建议闭环。
- 已完成本地HTTP API、健康检查和基础静态首页。
- 已完成KPI概览、对话问数、结果表和基础图表界面。
- 已完成指标口径/SQL/轨迹证据面板、数据字典、CSV导出和移动端布局。
- 已完成20条问题-SQL-结果标注集和自动化评估脚本。
- 已完成12条正常、边界、澄清与对抗系统测试，以及桌面/移动视觉回归。
- 已完成设计说明书前半部分：摘要、背景、架构、关键技术、交互与实现。
- 已完成实验、伦理、截图、总结、参考文献和附录，并生成18页Word/PDF。
- 已制定 15 天开发、测试、报告和提交计划。

## 当前目录

```text
README.md
docs/
  00_项目任务书.md
  01_需求拆解与验收矩阵.md
  02_开发与提交计划.md
  03_选题与数据合规说明.md
  04_每日进度/第01天.md
  04_每日进度/第02天.md
  04_每日进度/第03天.md
  04_每日进度/第04天.md
  04_每日进度/第05天.md
  04_每日进度/第06天.md
  04_每日进度/第07天.md
  04_每日进度/第08天.md
  04_每日进度/第09天.md
  04_每日进度/第10天.md
  04_每日进度/第11天.md
  04_每日进度/第12天.md
  04_每日进度/第13天.md
data/
  schema.sql
  business.db
  README.md
agent/
  repository.py
  safety.py
  planner.py
  analytics.py
  orchestrator.py
scripts/
  build_database.py
  validate_database.py
  check_ui.py
  build_benchmark.py
  run_evaluation.py
  run_system_tests.py
  capture_screenshots.py
  build_report.py
tests/
  test_repository.py
  test_safety.py
  test_planner.py
  test_analytics.py
  test_orchestrator.py
  test_api.py
  benchmark_questions.json
  benchmark_annotated.json
  test_benchmark.py
  system_cases.json
  test_system_cases.py
evaluation/
  results.json
  benchmark_results.csv
  summary.md
  system_results.json
  system_results.csv
  ui_qa.json
report/
  design_report.md
  人工智能原理与应用_1025007547_肖芯柠_企析经营问数决策智能体设计与实现.docx
  人工智能原理与应用_1025007547_肖芯柠_企析经营问数决策智能体设计与实现.pdf
screenshots/
  01_workbench.png
  02_inventory_sql.png
  03_dictionary.png
  04_mobile.png
app.py
web/
  index.html
  styles.css
  app.js
  vendor/
    lucide.min.js
```

## 计划功能

1. 自然语言问数与多轮澄清。
2. 销售额、毛利、订单、客户和库存指标分析。
3. 只读 SQL 安全网关。
4. 图表、明细表、SQL 与指标口径证据。
5. 情景模拟和人工复核提示。

## 每日提交原则

- 使用本人账号提交。
- 每次提交必须包含实际完成的文档、代码或测试。
- 不修改作者、提交时间或系统时钟。
- 不提前伪造未来日期的提交。
- 不接受未描述、未核验的第三方代码。

## 数据与安全

- 使用固定随机种子生成匿名仿真零售数据。
- 不采集身份证号、手机号、住址等无关个人信息。
- 数据库以只读账号访问。
- 生成 SQL 只允许 SELECT 或 WITH 查询。

## 后续里程碑

详细计划见 `docs/02_开发与提交计划.md`。最终提交前，本README将更新为完整运行说明。

