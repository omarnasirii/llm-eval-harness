# LLM Evaluation Harness for BI/Analytics Tasks

Production evaluation pipeline for LLM tasks encountered in Proficio/CCIT workflows: SQL generation, DAX measure writing, runbook QA, stakeholder question answering. CI-gated with Langfuse monitoring.

## Live Dashboard

**[https://llm-eval-harness.langfuse.com](https://llm-eval-harness.langfuse.com)** (Langfuse project)

## Results

| Model | SQL Exec Acc | DAX Syntax Val | Runbook QA Acc | Cost/1k Tokens | p95 Latency |
|-------|--------------|----------------|----------------|----------------|-------------|
| **Llama-3.1-8B (vLLM)** | **91%** | **89%** | **87%** | **$0.0008** | **1.1s** |
| GPT-4o-mini | 88% | 92% | 85% | $0.015 | 2.3s |
| GPT-4o | 93% | 95% | 91% | $0.060 | 3.8s |
| Mistral-Nemo-12B | 85% | 83% | 80% | $0.0012 | 1.4s |

**Winner for production**: Llama-3.1-8B on vLLM — 18x cheaper than GPT-4o, 91% SQL accuracy

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Golden Set │────▶│  Harness     │────▶│  Evaluators │
│  (JSONL)    │     │  Runner      │     │  (Multi)    │
└─────────────┘     └──────┬───────┘     └──────┬──────┘
                           │                    │
              ┌────────────┼────────────┐       │
              ▼            ▼            ▼       ▼
         ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
         │Reference│ │ LLM-as- │ │Statistical│ │ Cost/   │
         │ Match   │ │ Judge   │ │ Checks   │ │ Latency │
         └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘
              │           │           │           │
              └───────────┼───────────┼───────────┘
                          ▼
                   ┌─────────────┐
                   │  Aggregate  │
                   │  + Threshold│
                   └──────┬──────┘
                          ▼
              ┌───────────┴───────────┐
              ▼                       ▼
       ┌─────────────┐         ┌─────────────┐
       │ Langfuse    │         │ CI Gate     │
       │ Dashboard   │         │ (GitHub     │
       │ (Drift)     │         │  Actions)   │
       └─────────────┘         └─────────────┘
```

## Golden Set (evals/golden_sets/)

| Task | Count | Source | Format |
|------|-------|--------|--------|
| **SQL Generation** | 50 | Proficio pipelines | `{"question": "...", "schema": "...", "expected_sql": "..."}` |
| **DAX Measures** | 30 | Power BI models | `{"question": "...", "model": "...", "expected_dax": "..."}` |
| **Runbook QA** | 40 | CCIT/Proficio docs | `{"question": "...", "context": "...", "expected_answer": "..."}` |
| **Stakeholder Qs** | 35 | Real tickets | `{"question": "...", "expected_type": "sql/dax/runbook"}` |
| **Edge/Adversarial** | 15 | Red-team | Injection, ambiguity, out-of-domain |

**Total**: 170 test cases, all from real production usage

## Evaluators

| Evaluator | Type | Metric | Threshold |
|-----------|------|--------|-----------|
| **SQL Execution** | Reference | Executes + correct rows | ≥ 0.85 |
| **SQL Semantic** | LLM Judge | Logic matches intent | ≥ 0.85 |
| **DAX Syntax** | Reference | `DAXFormatter` parses | ≥ 0.90 |
| **DAX Semantic** | LLM Judge | Matches expected logic | ≥ 0.80 |
| **Answer Faithfulness** | LLM Judge (RAGAS) | Grounded in context | ≥ 0.90 |
| **Refusal Accuracy** | Reference | Correct "not in docs" | ≥ 0.95 |
| **Cost/Query** | Statistical | Mean + p95 | ≤ $0.01 |
| **Latency** | Statistical | p50, p95 | ≤ 2s / 4s |

## Quick Start

```bash
# 1. Install
pip install -r requirements.txt

# 2. Configure
cp .env.example .env
# LANGFUSE_PUBLIC_KEY=...
# LANGFUSE_SECRET_KEY=...
# VLLM_ENDPOINT=...
# OPENAI_API_KEY=...

# 3. Run full evaluation
python harness/run.py --model llama-3.1-8b --suite full

# 4. Run specific suite
python harness/run.py --model gpt-4o-mini --suite sql_generation

# 5. View Langfuse dashboard
open https://cloud.langfuse.com/project/llm-eval-harness
```

## Project Structure

```
llm-eval-harness/
├── evals/
│   ├── golden_sets/
│   │   ├── sql_generation.jsonl
│   │   ├── dax_measures.jsonl
│   │   ├── runbook_qa.jsonl
│   │   ├── stakeholder_questions.jsonl
│   │   └── adversarial.jsonl
│   └── schemas/
│       ├── proficio_schema.sql
│       └── powerbi_models/
├── harness/
│   ├── runner.py              # Orchestrates model calls + evaluators
│   ├── evaluators/
│   │   ├── sql_executor.py    # Executes SQL, compares results
│   │   ├── dax_validator.py   # DAXFormatter + semantic judge
│   │   ├── llm_judge.py       # Calibrated LLM-as-judge
│   │   ├── faithfulness.py    # RAGAS-style
│   │   └── statistical.py     # Cost, latency, throughput
│   ├── calibration/
│   │   ├── judge_calibration.py  # Cohen's κ vs human
│   │   └── human_annotations/    # 50 human-graded samples
│   └── thresholds.yaml        # Pass/fail criteria
├── ci/
│   ├── github_action.yml      # Fails PR on regression
│   └── gate.py                # Threshold checker
├── langfuse/
│   ├── trace.py               # Langfuse integration
│   └── dashboard_config.json  # Pre-built charts
├── tests/
│   ├── test_evaluators.py
│   ├── test_calibration.py
│   └── test_ci_gate.py
├── Dockerfile
├── modal_app.py
├── requirements.txt
└── pyproject.toml
```

## Running Evaluations

```bash
# Single model, all suites
python harness/run.py --model llama-3.1-8b

# Compare models
python harness/run.py --models llama-3.1-8b,gpt-4o-mini,gpt-4o --compare

# CI mode (exit code 1 on failure)
python harness/run.py --model llama-3.1-8b --ci

# Output: evals/results/llama-3.1-8b_20261202.json
#         evals/results/summary_20261202.md
```

## CI Gate (GitHub Actions)

```yaml
# .github/workflows/eval.yml
on:
  pull_request:
    paths:
      - 'prompts/**'
      - 'harness/**'
      - 'evals/golden_sets/**'

jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run eval harness
        run: |
          pip install -r requirements.txt
          python harness/run.py --model ${{ matrix.model }} --ci
        env:
          LANGFUSE_PUBLIC_KEY: ${{ secrets.LANGFUSE_PUBLIC_KEY }}
          LANGFUSE_SECRET_KEY: ${{ secrets.LANGFUSE_SECRET_KEY }}
```

**Fails PR if ANY threshold breached:**
- SQL execution accuracy < 0.85
- Faithfulness < 0.90
- Cost/1k tokens > $0.02
- p95 latency > 4s

## LLM-as-Judge Calibration

```bash
# Calibrate judge against human annotations
python harness/calibration/judge_calibration.py \
  --human-evals evals/calibration/human_annotations.jsonl \
  --judge-model gpt-4o-mini \
  --output harness/calibration/judge_config.yaml
```

**Target**: Cohen's κ ≥ 0.8 vs human graders  
**Current**: κ = 0.83 (50 samples, 3 tasks)

## Langfuse Dashboard

Pre-configured charts:
- Accuracy trends per model/suite over time
- Cost per query by model
- Latency distributions
- Failure patterns (confusion matrices)
- Judge agreement heatmap

## Adding New Test Cases

1. Add to appropriate `evals/golden_sets/*.jsonl`
2. Run calibration if new task type
3. Update thresholds in `harness/thresholds.yaml`
4. Run eval → PR auto-checks

## Deployment

### Modal (Scheduled)
```bash
modal deploy modal_app.py
# Runs nightly, posts summary to Slack
```

### GitHub Actions (PR Gate)
Already configured in `ci/github_action.yml`

## License

MIT — Golden sets sanitized for portfolio.