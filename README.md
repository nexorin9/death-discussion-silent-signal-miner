# 死亡讨论沉默信号挖掘器

从死亡病例讨论记录中挖掘被系统性忽略的教训。分析多年数据，检测哪些类型的高风险因素从未在讨论中被提及但实际反复出现，生成"沉默的教训"报告，帮助医院质控科和医务科发现死亡病例讨论中的系统性学习盲区。

## 核心功能

- **沉默信号检测**：对比「应讨论的高危因素」与「实际讨论中提到的」，发现系统性沉默模式
- **多维度分析**：按科室、时间趋势、风险类别多维度分析沉默比例
- **原因推测**：基于沉默特征推测可能原因（规则 + LLM）
- **可视化报告**：生成交互式 HTML 报告，支持热力图、折线图、雷达图等
- **知识库支撑**：内置常见死因与高危因素映射表，支持 ICD 编码和临床指南

## 技术栈

- **Python 3.10+**：核心语言
- **pandas**：数据处理
- **jieba**：中文分词与关键词提取
- **Jinja2**：HTML 模板渲染
- **ECharts**：交互式图表
- **OpenAI API**（可选）：沉默原因 LLM 推测

## 项目结构

```
death-discussion-silent-signal-miner/
├── .gitignore
├── README.md
├── buymeacoffee.png
├── requirements.txt
├── .env.example
├── data/
│   ├── sample_death_discussion.csv    # 样例死亡讨论数据
│   └── sample_clinical_knowledge.csv  # 样例临床知识库
├── src/
│   ├── models.py                      # 数据模型定义
│   ├── data_loader.py                 # CSV 数据读取
│   ├── nlp_extractor.py               # NLP 风险因素提取
│   ├── knowledge_base.py              # 临床知识库
│   ├── silence_detector.py            # 沉默信号检测引擎
│   ├── silence_reason_generator.py    # 沉默原因推测
│   ├── llm_client.py                  # LLM API 封装
│   ├── report_generator.py            # 报告生成器
│   ├── visualizer.py                  # ECharts 可视化
│   ├── html_renderer.py               # HTML 报告渲染
│   ├── main.py                        # CLI 主入口
│   ├── cli.py                         # CLI 包装器
│   └── logger.py                      # 日志模块
├── templates/
│   └── report_template.html           # 报告 HTML 模板
├── scripts/
│   └── generate_sample_data.py        # 示例数据生成脚本
├── tests/                             # 单元测试
└── output/                            # 分析结果输出
```

## 安装

### 环境要求

- Python 3.10 或更高版本
- Windows / Linux / macOS

### 安装步骤

```bash
# 1. 克隆项目
git clone <repo-url>
cd death-discussion-silent-signal-miner

# 2. 创建虚拟环境（推荐）
python -m venv .venv

# 3. 激活虚拟环境
# Linux/Mac:
source .venv/bin/activate
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Windows CMD:
.venv\Scripts\activate.bat

# 4. 安装依赖
pip install -r requirements.txt

# 5. （可选）配置 LLM API Key
cp .env.example .env
# 编辑 .env 填入您的 OPENAI_API_KEY
```

### 验证安装

```bash
# 运行帮助命令验证安装
python src/main.py --help

# 运行测试套件
pytest tests/ -v
```

## 快速开始

```bash
# 使用样例数据运行（无需 LLM）
python src/main.py \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/report.html \
    --use-llm false

# 使用真实 LLM 生成沉默原因（如已配置 API Key）
python src/main.py \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/report_llm.html \
    --use-llm true
```

### 使用示例与输出

**示例 1：基础分析（无 LLM）**

```bash
$ python src/main.py \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/report.html \
    --verbose

[1/6] 加载死亡讨论记录...
      成功加载 20 条讨论记录（2020-2024）
[2/6] 初始化临床知识库...
      知识库包含 14 个病种，8 个科室，85 个高危因素
[3/6] NLP 提取风险因素...
      提取 43 处风险提及，34 个唯一因素
[4/6] 检测沉默信号模式...
      发现 64 个沉默高危因素（沉默率 71.91%）
[5/6] 生成沉默原因分析...
      使用规则模式生成原因（无 LLM API Key）
[6/6] 保存报告...
      HTML 报告已保存: output/report.html
```

**示例 2：查看帮助**

```bash
$ python src/main.py --help

usage: main.py [-h] [--input INPUT] [--knowledge KNOWLEDGE]
               [--output OUTPUT] [--format {html,json,markdown,all}]
               [--use-llm] [--top-silence TOP_SILENCE]
               [--min-score MIN_SCORE] [--skip-validation]
               [--verbose] [--dry-run] [--theme {light,dark}]

死亡讨论沉默信号挖掘器 - 从死亡病例讨论记录中挖掘被系统性忽略的教训

可选参数:
  -h, --help            显示帮助信息
  --input INPUT         死亡讨论数据 CSV 路径
  --knowledge KNOWLEDGE 临床知识库 CSV 路径
  --output OUTPUT       输出文件路径
  --format {html,json,markdown,all}
                        输出格式（默认: html）
  --use-llm             使用 LLM 生成沉默原因
  --top-silence TOP_SILENCE
                        展示 Top N 沉默因素（默认: 20）
  --min-score MIN_SCORE 沉默分数阈值（默认: 0.0）
  --skip-validation      跳过数据验证
  --verbose             输出详细日志
  --dry-run             仅加载数据，不生成报告
  --theme {light,dark}  报告主题（默认: light）
```

**示例 3：CLI 子命令使用**

```bash
# 查看知识库统计
$ python src/cli.py init-knowledge --list

知识库统计:
- 条目数: 19
- 病种数: 17
- 科室数: 8
- 高危因素数: 85

# 分析死亡讨论数据
$ python src/cli.py analyze \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/cli_report.html

正在分析死亡讨论数据...
成功生成报告: output/cli_report.html

# 启动本地服务器预览报告
$ python src/cli.py serve --port 8080 --open
启动 HTTP 服务器: http://localhost:8080
正在打开浏览器...
```

**示例 4：生成多种格式输出**

```bash
# 同时生成 HTML、JSON、Markdown 报告
$ python src/main.py \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/full_report \
    --format all

[6/6] 保存报告...
      HTML 报告已保存: output/full_report.html
      JSON 报告已保存: output/full_report.json
      Markdown 报告已保存: output/full_report.md
```

## 输入数据格式

### 死亡讨论数据 (CSV)

| 列名 | 类型 | 说明 |
|------|------|------|
| date | 日期 | 讨论日期，格式 YYYY-MM-DD |
| department | 字符串 | 科室名称 |
| discussion_text | 字符串 | 讨论文本内容 |
| mentioned_factors | 字符串（可选） | 提到的风险因素，逗号分隔 |

### 临床知识库 (CSV)

| 列名 | 类型 | 说明 |
|------|------|------|
| disease | 字符串 | 病种名称 |
| department | 字符串 | 科室名称 |
| expected_factors | 字符串 | 应讨论的高危因素，逗号分隔 |
| source | 字符串 | 来源（ICD编码/临床指南等） |

## 输出

### 输出格式

程序支持三种输出格式：

| 格式 | 说明 | 适用场景 |
|------|------|----------|
| HTML | 交互式可视化报告 | 日常分析、汇报演示 |
| JSON | 结构化数据 | 数据对接、程序集成 |
| Markdown | 纯文本报告 | 快速查看、邮件分享 |
| ALL | 同时输出上述三种格式 | 全面分析存档 |

### HTML 报告内容

生成的 HTML 报告包含以下章节：

1. **报告头部**：标题、生成时间、数据范围（日期范围、记录数、科室数）
2. **摘要卡片**：总讨论数、沉默因素数、整体沉默率、关键级沉默数
3. **执行摘要**：整体沉默情况、因素分布、重点关注领域
4. **沉默风险因素排名**：可排序表格，显示排名、因素名称、类别、重要性、沉默分数、涉及科室、可能原因
5. **可视化分析**：ECharts 交互式图表（沉默排名柱状图、科室对比热力图、风险雷达图等）
6. **科室对比**：各科室沉默率对比卡片
7. **改进建议**：按优先级分类的质控改进建议
8. **页脚**：打赏支持信息

### JSON 输出结构

```json
{
  "report_info": {
    "title": "死亡讨论沉默信号分析报告",
    "generated_at": "2024-01-15T10:30:00",
    "data_range": { "start": "2020-01-01", "end": "2024-12-31" },
    "total_discussions": 20,
    "departments": ["心内科", "神经内科", "呼吸科"]
  },
  "summary": {
    "total_silent_factors": 64,
    "overall_silence_rate": 71.91,
    "critical_count": 1,
    "important_count": 5
  },
  "silent_factors_ranking": [...],
  "department_comparison": [...],
  "temporal_trends": {...},
  "recommendations": [...]
}
```

### Markdown 输出

纯文本格式，适合快速查看或嵌入文档：

```markdown
# 死亡讨论沉默信号分析报告

## 执行摘要
整体沉默率: 71.91%
沉默高危因素: 64 个

## 沉默风险因素 TOP 10
| 排名 | 风险因素 | 类别 | 重要性 | 沉默分数 |
|------|----------|------|--------|----------|
| 1 | 凝血功能障碍 | 凝血功能 | 中等 | 0.85 |
...
```

## 参数说明

| 参数 | 说明 |
|------|------|
| `--input` | 死亡讨论数据 CSV 路径 |
| `--knowledge` | 临床知识库 CSV 路径 |
| `--output` | 输出文件路径（.html 或 .json） |
| `--format` | 输出格式：html（默认）或 json |
| `--use-llm` | 是否使用 LLM 生成沉默原因：true 或 false（默认 false） |
| `--verbose` | 输出详细日志 |

## CLI 子命令

```bash
# 分析命令
python src/cli.py analyze --input data/sample_death_discussion.csv

# 初始化知识库
python src/cli.py init-knowledge --disease "急性心肌梗死"

# Dry run（不调用 LLM）
python src/cli.py analyze --input data/sample_death_discussion.csv --dry-run
```

## 常见问题

### Q1: 运行时提示 "No module named 'xxx'"？

**A:** 依赖未安装。请运行 `pip install -r requirements.txt` 安装所有依赖。

### Q2: 如何准备死亡讨论数据？

**A:** 需要准备 CSV 文件，包含以下列：
- `date`：讨论日期，格式 YYYY-MM-DD
- `department`：科室名称
- `discussion_text`：讨论文本内容
- `mentioned_factors`（可选）：已提取的风险因素，逗号分隔

示例数据参考 `data/sample_death_discussion.csv`。

### Q3: 沉默率很高正常吗？

**A:** 是的，这是正常现象。沉默率 = 沉默因素数 / 应讨论因素总数。本系统的知识库包含约 85 个高危因素，单次讨论通常只提及其中 3-5 个，因此沉默率通常在 60%-90% 之间。**重点关注的是沉默分数（Silence Score）高且多年从未提及的因素**，这些才是真正需要质控关注的盲区。

### Q4: 没有 LLM API Key 能否正常使用？

**A:** 可以。系统内置基于规则的沉默原因推测模式（`--use-llm false`），可正常生成完整报告。LLM 模式仅用于生成更人性化的原因分析。

### Q5: 如何提高风险因素提取准确性？

**A:**
1. 确保讨论文本质量（完整、无截断）
2. 使用 `--verbose` 查看提取过程
3. 可在 `data/sample_clinical_knowledge.csv` 中扩展知识库
4. 如需识别特定缩写，可修改 `src/nlp_extractor.py` 中的 `ABBREVIATION_MAP`

### Q6: 报告中的 "沉默分数" 如何计算？

**A:** `沉默分数 = 从未提及次数 × 重要性权重`

- 从未提及次数：某因素在所有讨论中从未被提及的年数
- 重要性权重：关键级=1.0，重要级=0.7，中等级=0.4，一般级=0.2

### Q7: 支持哪些科室和病种？

**A:** 内置知识库覆盖 8 个常见科室（心内科、神经内科、呼吸科、消化科、肾内科、内分泌科、血液科、ICU）和 17 个典型病种。支持自定义扩展知识库。

### Q8: 如何导出/导入知识库？

**A:**

```bash
# 导出知识库为 JSON
python src/cli.py init-knowledge --export knowledge.json

# 从 JSON 导入
python -c "from src.knowledge_base import ClinicalKnowledgeBase; kb = ClinicalKnowledgeBase(); kb.from_json('knowledge.json')"
```

### Q9: 报告无法打开或显示异常？

**A:**
1. 确保使用现代浏览器（Chrome、Firefox、Edge、Safari 最新版）
2. HTML 报告需要网络连接以加载 ECharts CDN
3. 如需离线使用，可将 `templates/report_template.html` 中的 CDN 链接替换为本地文件

### Q10: 如何批量分析多年数据？

**A:** 将多年数据合并到一个 CSV 文件中（保持相同列结构），或使用脚本批量处理：

```bash
for year in 2020 2021 2022 2023 2024; do
    python src/main.py \
        --input data/discussion_$year.csv \
        --knowledge data/sample_clinical_knowledge.csv \
        --output output/report_$year.html \
        --verbose
done
```

## 核心概念

### 沉默信号

指在死亡病例讨论中，**应被讨论但实际从未或很少被提及**的高危因素。这类信号可能揭示：
- 科室培训盲区
- 质控检查遗漏项
- 特定风险因素的识别能力不足
- 系统性的认知偏差

### 沉默分数 (Silence Score)

量化指标：`沉默分数 = 从未提及次数 / 应提及总次数 × 重要性权重`

分数越高，说明该风险因素被系统性忽略的程度越严重。

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
