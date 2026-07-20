<div align="center">

# 🛡️ EVALIA 
### *Industrial-grade LLM Evaluation & Synthetic Data Platform*

[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Next.js 14](https://img.shields.io/badge/Next.js_14-black?style=for-the-badge&logo=next.js)](https://nextjs.org/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python)](https://python.org)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-38B2AC?style=for-the-badge&logo=tailwind-css)](https://tailwindcss.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

**Stop shipping hallucinating RAGs.**  
Evalia is an end-to-end LLMOps platform featuring synthetic data generation (Evol-Instruct), automated quality metrics (Faithfulness & Answer Relevance), an async execution engine, and a CI/CD Quality Gate for GitHub Actions.

[Architecture](#-architecture) · [Quickstart](#-quickstart) · [Metrics](#-evaluation-metrics) · [CI/CD Quality Gate](#-cicd-quality-gate)

</div>

---

## ✨ Key Features

- 🎯 **LLM-as-a-Judge Engine**: Atomic statement decomposition for *Faithfulness* & cosine similarity embeddings for *Answer Relevance*.
- 🧬 **Synthetic Data Generator (Evol-Instruct)**: Convert raw PDFs/Markdown into multi-hop, complex test datasets automatically.
- ⚡ **Async Infrastructure**: FastAPI + Async SQLAlchemy + Background Task Workers with real-time status polling & cost tracking.
- 💎 **Cyber-Glass Dashboard**: Sleek Next.js 14 App Router UI with real-time inspection, visual RAG debugger, and score filtering.
- 🚧 **CI/CD Quality Gate**: Dedicated CLI runner to block PRs on GitHub Actions if quality scores drop below thresholds.

---

## 🏗️ Architecture

```text
┌────────────────────────────────────────────────────────────────────────┐
│                        NEXT.JS 14 DASHBOARD                            │
│           (Analytics, RAG Inspector, Motion & Glassmorphism)           │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ REST API (/api/v1)
┌───────────────────────────────────▼────────────────────────────────────┐
│                           FASTAPI BACKEND                              │
│         (Async Routes, Background Workers & SQLite Persistence)        │
└──────────┬────────────────────────┬──────────────────────────┬─────────┘
           │                        │                          │
┌──────────▼──────────┐  ┌──────────▼──────────┐  ┌────────────▼──────────┐
│  LLM-AS-A-JUDGE     │  │   EVOL-INSTRUCT    │  │    CI/CD RUNNER        │
│ (Faithfulness &     │  │ (Synthetic Dataset │  │ (GitHub Actions Gate   │
│  Answer Relevance)  │  │    Generation)     │  │   & Markdown Reports)  │
└─────────────────────┘  └────────────────────┘  └────────────────────────┘
```

---

## 🚀 Quickstart

### Prerequisites

- **Python**: 3.11+
- **Node.js**: 18+ & npm
- **OpenAI API Key**

### 1. Backend Setup

```bash
# Clone the repository
git clone https://github.com/your-repo/evalia.git
cd evalia

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
# Edit .env and set your OPENAI_API_KEY
```

Launch the FastAPI backend server:

```bash
python main_jalon3.py
```
> 🌐 **Backend Server**: `http://localhost:8000`  
> 📑 **Interactive Swagger API Docs**: `http://localhost:8000/docs`

---

### 2. Frontend Dashboard Setup

In a new terminal window:

```bash
cd frontend

# Install dependencies
npm install

# Run the development server
npm run dev
```
> 💎 **Dashboard URL**: `http://localhost:3000`

---

## 📊 Evaluation Metrics

Evalia implements strict mathematical scoring between **0.0 and 1.0**:

1. **Faithfulness (Anti-Hallucination)**:
   - Decomposes generated answers into atomic factual statements.
   - Evaluates direct context entailment for each statement.
   - $\text{Faithfulness Score} = \frac{\text{Supported Statements}}{\text{Total Statements}}$

2. **Answer Relevance**:
   - Retro-generates 3 candidate questions from the generated answer.
   - Computes cosine similarity between the original prompt embedding and retro-generated question embeddings using `text-embedding-3-small`.
   - $\text{Answer Relevance} = \frac{1}{N} \sum_{i=1}^{N} \cos(\vec{E}_{\text{orig}}, \vec{E}_{i})$

---

## 🧬 Synthetic Data Generator (Evol-Instruct)

Automatically convert unlabelled Markdown or PDF documents into high-quality RAG evaluation datasets.

```python
from dataset_generator import SyntheticDataGenerator

generator = SyntheticDataGenerator(model_name="gpt-4o-mini")
dataset = await generator.generate_from_text(
    text=document_content,
    num_items=5,
    mutation_probability=0.6 # Apply Evol-Instruct mutations
)

# Export dataset to JSON or CSV
dataset.export_json("synthetic_eval_dataset.json")
dataset.export_csv("synthetic_eval_dataset.csv")
```

---

## 🚧 CI/CD Quality Gate

Block low-quality Pull Requests automatically using our standalone CLI runner and GitHub Actions.

### CLI Runner Usage

```bash
python ci/eval_runner.py \
  --api-url "http://localhost:8000" \
  --dataset-path "ci/test_dataset_ci.json" \
  --min-faithfulness 0.85 \
  --min-relevance 0.80 \
  --output-report "pr_report.md"
```

### GitHub Actions Workflow (`.github/workflows/rag_eval_gate.yml`)

Add your `OPENAI_API_KEY` to GitHub Repository Secrets. The workflow will automatically post a sticky Markdown report on every PR:

```yaml
name: RAG Quality Gate CI/CD
on:
  pull_request:
    branches: [ main, dev ]

jobs:
  rag_quality_gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install -r requirements.txt
      - run: python main_jalon3.py &
      - run: python ci/eval_runner.py --min-faithfulness 0.85 --min-relevance 0.80
      - uses: marocchino/sticky-pull-request-comment@v2
        with:
          path: ci_eval_report.md
```

---

## 📁 Repository Structure

```text
EVALIA/
├── api/                     # FastAPI App (Routes, Models, Tasks, DB)
│   ├── database.py          # SQLAlchemy Async Engine & Session
│   ├── models.py            # EvaluationJob ORM Model
│   ├── schemas.py           # Pydantic v2 Request/Response Schemas
│   ├── tasks.py             # Live Background Tasks
│   └── routes.py            # /api/v1 Endpoints
├── ci/                      # CI/CD Runner & Formatter
│   ├── eval_runner.py       # Standalone CLI Quality Gate Runner
│   ├── report_formatter.py  # GitHub Markdown PR Comment Formatter
│   └── test_dataset_ci.json # Standardized Test Dataset
├── dataset_generator/       # Evol-Instruct Synthetic Data Generator
│   ├── generator.py         # Evol-Instruct Mutation Engine
│   └── schemas.py           # Synthetic Item & Dataset Schemas
├── frontend/                # Next.js 14 App Router UI (Clean Glass)
│   ├── app/                 # Pages & Layout
│   ├── components/          # Analytics, Job Monitor, RAG Inspector
│   └── lib/api.ts           # Frontend API Integration Layer
├── evaluator.py             # Orchestrator for RAG Evaluation
├── metrics.py               # Faithfulness & Relevance LLM-Judge Metrics
├── schemas.py               # Core Pydantic Schemas
├── main_jalon3.py           # Backend Web Server Launcher
├── main_jalon5.py           # Local CI Simulation Launcher
└── requirements.txt         # Python Dependencies
```

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
