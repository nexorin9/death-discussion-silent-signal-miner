# Death Discussion Silent Signal Miner

Extract systematically overlooked lessons from death case discussion records. Analyze multi-year data to detect which types of high-risk factors have never been mentioned in discussions but actually recur repeatedly, generating "Silent Lessons" reports to help hospital quality control and medical affairs departments discover systemic learning blind spots in death case discussions.

## Core Features

- **Silent Signal Detection**: Compare "high-risk factors that should be discussed" vs "actually mentioned in discussions" to discover systemic silence patterns
- **Multi-dimensional Analysis**: Analyze silence ratio by department, time trends, and risk categories
- **Reason Inference**: Infer possible causes based on silence characteristics (rules + LLM)
- **Visual Report**: Generate interactive HTML reports with heatmaps, line charts, radar charts, etc.
- **Knowledge Base Support**: Built-in mapping of common causes of death and high-risk factors, supporting ICD codes and clinical guidelines

## Tech Stack

- **Python 3.10+**: Core language
- **pandas**: Data processing
- **jieba**: Chinese word segmentation and keyword extraction
- **Jinja2**: HTML template rendering
- **ECharts**: Interactive charts
- **OpenAI API** (optional): LLM-based silence reason inference

## Project Structure

```
death-discussion-silent-signal-miner/
├── .gitignore
├── README.md
├── buymeacoffee.png
├── requirements.txt
├── .env.example
├── data/
│   ├── sample_death_discussion.csv    # Sample death discussion data
│   └── sample_clinical_knowledge.csv  # Sample clinical knowledge base
├── src/
│   ├── models.py                      # Data model definitions
│   ├── data_loader.py                 # CSV data loading
│   ├── nlp_extractor.py               # NLP risk factor extraction
│   ├── knowledge_base.py              # Clinical knowledge base
│   ├── silence_detector.py            # Silent signal detection engine
│   ├── silence_reason_generator.py    # Silence reason inference
│   ├── llm_client.py                  # LLM API wrapper
│   ├── report_generator.py            # Report generator
│   ├── visualizer.py                  # ECharts visualization
│   ├── html_renderer.py               # HTML report rendering
│   ├── main.py                        # CLI main entry
│   ├── cli.py                         # CLI wrapper
│   └── logger.py                      # Logging module
├── templates/
│   └── report_template.html           # Report HTML template
├── scripts/
│   └── generate_sample_data.py        # Sample data generation script
├── tests/                             # Unit tests
└── output/                            # Analysis result output
```

## Installation

### Environment Requirements

- Python 3.10 or higher
- Windows / Linux / macOS

### Installation Steps

```bash
# 1. Clone the project
git clone <repo-url>
cd death-discussion-silent-signal-miner

# 2. Create virtual environment (recommended)
python -m venv .venv

# 3. Activate virtual environment
# Linux/Mac:
source .venv/bin/activate
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Windows CMD:
.venv\Scripts\activate.bat

# 4. Install dependencies
pip install -r requirements.txt

# 5. (Optional) Configure LLM API Key
cp .env.example .env
# Edit .env and fill in your OPENAI_API_KEY
```

### Verify Installation

```bash
# Run help command to verify installation
python src/main.py --help

# Run test suite
pytest tests/ -v
```

## Quick Start

```bash
# Run with sample data (no LLM required)
python src/main.py \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/report.html \
    --use-llm false

# Use real LLM for silence reason inference (if API Key is configured)
python src/main.py \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/report_llm.html \
    --use-llm true
```

### Usage Examples and Output

**Example 1: Basic Analysis (without LLM)**

```bash
$ python src/main.py \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/report.html \
    --verbose

[1/6] Loading death discussion records...
      Successfully loaded 20 discussion records (2020-2024)
[2/6] Initializing clinical knowledge base...
      Knowledge base contains 14 diseases, 8 departments, 85 high-risk factors
[3/6] NLP extracting risk factors...
      Extracted 43 risk mentions, 34 unique factors
[4/6] Detecting silent signal patterns...
      Found 64 silent high-risk factors (silence rate 71.91%)
[5/6] Generating silence reason analysis...
      Using rule-based mode (no LLM API Key)
[6/6] Saving report...
      HTML report saved: output/report.html
```

**Example 2: View Help**

```bash
$ python src/main.py --help

usage: main.py [-h] [--input INPUT] [--knowledge KNOWLEDGE]
               [--output OUTPUT] [--format {html,json,markdown,all}]
               [--use-llm] [--top-silence TOP_SILENCE]
               [--min-score MIN_SCORE] [--skip-validation]
               [--verbose] [--dry-run] [--theme {light,dark}]

Death Discussion Silent Signal Miner - Extract systematically overlooked lessons
from death case discussion records

Optional arguments:
  -h, --help            Show help message
  --input INPUT         Death discussion data CSV path
  --knowledge KNOWLEDGE Clinical knowledge base CSV path
  --output OUTPUT       Output file path
  --format {html,json,markdown,all}
                        Output format (default: html)
  --use-llm             Use LLM to generate silence reasons
  --top-silence TOP_SILENCE
                        Show top N silent factors (default: 20)
  --min-score MIN_SCORE Silence score threshold (default: 0.0)
  --skip-validation      Skip data validation
  --verbose             Output detailed logs
  --dry-run             Load data only, do not generate report
  --theme {light,dark}  Report theme (default: light)
```

**Example 3: CLI Subcommand Usage**

```bash
# View knowledge base statistics
$ python src/cli.py init-knowledge --list

Knowledge base statistics:
- Entries: 19
- Diseases: 17
- Departments: 8
- High-risk factors: 85

# Analyze death discussion data
$ python src/cli.py analyze \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/cli_report.html

Analyzing death discussion data...
Report generated successfully: output/cli_report.html

# Start local server to preview report
$ python src/cli.py serve --port 8080 --open
Starting HTTP server: http://localhost:8080
Opening browser...
```

**Example 4: Generate Multiple Format Output**

```bash
# Generate HTML, JSON, and Markdown reports simultaneously
$ python src/main.py \
    --input data/sample_death_discussion.csv \
    --knowledge data/sample_clinical_knowledge.csv \
    --output output/full_report \
    --format all

[6/6] Saving report...
      HTML report saved: output/full_report.html
      JSON report saved: output/full_report.json
      Markdown report saved: output/full_report.md
```

## Input Data Format

### Death Discussion Data (CSV)

| Column | Type | Description |
|--------|------|-------------|
| date | Date | Discussion date, format YYYY-MM-DD |
| department | String | Department name |
| discussion_text | String | Discussion text content |
| mentioned_factors | String (optional) | Mentioned risk factors, comma-separated |

### Clinical Knowledge Base (CSV)

| Column | Type | Description |
|--------|------|-------------|
| disease | String | Disease name |
| department | String | Department name |
| expected_factors | String | High-risk factors that should be discussed, comma-separated |
| source | String | Source (ICD codes / clinical guidelines, etc.) |

## Output

### Output Formats

The program supports three output formats:

| Format | Description | Use Case |
|--------|-------------|----------|
| HTML | Interactive visualization report | Daily analysis, presentation demos |
| JSON | Structured data | Data integration, programmatic use |
| Markdown | Plain text report | Quick view, email sharing |
| ALL | All three formats above | Comprehensive analysis and archiving |

### HTML Report Content

The generated HTML report contains the following sections:

1. **Report Header**: Title, generation time, data range (date range, record count, department count)
2. **Summary Cards**: Total discussions, silent factors, overall silence rate, critical-level count
3. **Executive Summary**: Overall silence situation, factor distribution, key areas of concern
4. **Silent Risk Factors Ranking**: Sortable table showing rank, factor name, category, importance, silence score, departments involved, possible reasons
5. **Visual Analysis**: ECharts interactive charts (silent ranking bar chart, department comparison heatmap, risk radar chart, etc.)
6. **Department Comparison**: Department silence rate comparison cards
7. **Improvement Suggestions**: Priority-categorized quality control improvement suggestions
8. **Footer**: Donation support information

### JSON Output Structure

```json
{
  "report_info": {
    "title": "Death Discussion Silent Signal Analysis Report",
    "generated_at": "2024-01-15T10:30:00",
    "data_range": { "start": "2020-01-01", "end": "2024-12-31" },
    "total_discussions": 20,
    "departments": ["Cardiology", "Neurology", "Respiratory"]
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

### Markdown Output

Plain text format, suitable for quick viewing or embedding in documents:

```markdown
# Death Discussion Silent Signal Analysis Report

## Executive Summary
Overall silence rate: 71.91%
Silent high-risk factors: 64

## TOP 10 Silent Risk Factors
| Rank | Risk Factor | Category | Importance | Silence Score |
|------|-------------|----------|------------|---------------|
| 1 | Coagulation dysfunction | Coagulation | Medium | 0.85 |
...
```

## Parameter Description

| Parameter | Description |
|-----------|-------------|
| `--input` | Death discussion data CSV path |
| `--knowledge` | Clinical knowledge base CSV path |
| `--output` | Output file path (.html or .json) |
| `--format` | Output format: html (default) or json |
| `--use-llm` | Whether to use LLM to generate silence reasons: true or false (default false) |
| `--verbose` | Output detailed logs |

## CLI Subcommands

```bash
# Analyze command
python src/cli.py analyze --input data/sample_death_discussion.csv

# Initialize knowledge base
python src/cli.py init-knowledge --disease "Acute Myocardial Infarction"

# Dry run (no LLM calls)
python src/cli.py analyze --input data/sample_death_discussion.csv --dry-run
```

## FAQ

### Q1: Getting "No module named 'xxx'" error?

**A:** Dependencies not installed. Please run `pip install -r requirements.txt` to install all dependencies.

### Q2: How to prepare death discussion data?

**A:** Prepare a CSV file with the following columns:
- `date`: Discussion date, format YYYY-MM-DD
- `department`: Department name
- `discussion_text`: Discussion text content
- `mentioned_factors` (optional): Pre-extracted risk factors, comma-separated

Refer to `data/sample_death_discussion.csv` for sample data.

### Q3: Is a high silence rate normal?

**A:** Yes, this is normal. Silence rate = Silent factors / Total factors that should be discussed. The system's knowledge base contains approximately 85 high-risk factors, and a single discussion typically mentions only 3-5 of them, so the silence rate is usually between 60%-90%. **The focus should be on factors with high Silence Scores that have never been mentioned over many years** - these are the real blind spots requiring quality control attention.

### Q4: Can the system work without an LLM API Key?

**A:** Yes. The system has a built-in rule-based silence reason inference mode (`--use-llm false`) and can generate complete reports. LLM mode is only used for more humanized reason analysis.

### Q5: How to improve risk factor extraction accuracy?

**A:**
1. Ensure discussion text quality (complete, no truncation)
2. Use `--verbose` to view extraction process
3. Expand the knowledge base in `data/sample_clinical_knowledge.csv`
4. To recognize specific abbreviations, modify `ABBREVIATION_MAP` in `src/nlp_extractor.py`

### Q6: How is the "Silence Score" in the report calculated?

**A:** `Silence Score = Never Mentioned Count × Importance Weight`

- Never mentioned count: Number of years a factor was never mentioned in all discussions
- Importance weight: Critical=1.0, Important=0.7, Medium=0.4, General=0.2

### Q7: Which departments and diseases are supported?

**A:** The built-in knowledge base covers 8 common departments (Cardiology, Neurology, Respiratory, Gastroenterology, Nephrology, Endocrinology, Hematology, ICU) and 17 typical diseases. Custom knowledge base expansion is supported.

### Q8: How to export/import knowledge base?

**A:**

```bash
# Export knowledge base as JSON
python src/cli.py init-knowledge --export knowledge.json

# Import from JSON
python -c "from src.knowledge_base import ClinicalKnowledgeBase; kb = ClinicalKnowledgeBase(); kb.from_json('knowledge.json')"
```

### Q9: Report won't open or displays abnormally?

**A:**
1. Ensure using a modern browser (Chrome, Firefox, Edge, Safari latest version)
2. HTML report requires network connection to load ECharts CDN
3. For offline use, replace CDN links in `templates/report_template.html` with local files

### Q10: How to batch analyze multi-year data?

**A:** Merge multi-year data into one CSV file (maintaining the same column structure), or use script for batch processing:

```bash
for year in 2020 2021 2022 2023 2024; do
    python src/main.py \
        --input data/discussion_$year.csv \
        --knowledge data/sample_clinical_knowledge.csv \
        --output output/report_$year.html \
        --verbose
done
```

## Core Concepts

### Silent Signal

Refers to high-risk factors that **should be discussed but actually never or rarely mentioned** in death case discussions. This type of signal may reveal:
- Department training blind spots
- Quality control inspection omissions
- Insufficient recognition ability for specific risk factors
- Systemic cognitive bias

### Silence Score

Quantitative metric: `Silence Score = Never Mentioned Count / Should Be Mentioned Count × Importance Weight`

Higher scores indicate more severe systemic neglect of that risk factor.

## License

MIT License
