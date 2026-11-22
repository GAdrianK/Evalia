<div align="center">

# 🛡️ EVALIA-Agent (`v2.0.0`)
### *Enterprise CI/CD Governance, Multi-Step Trajectory Evaluation & OWASP Agentic 2026 / EU AI Act Red-Teaming Platform*

[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python)](https://python.org)
[![Pydantic v2](https://img.shields.io/badge/Pydantic_v2-Strict-E92063?style=for-the-badge&logo=pydantic)](https://docs.pydantic.dev/)
[![Inspect AI (UK AISI)](https://img.shields.io/badge/Inspect_AI-UK_AISI_Sandbox-005571?style=for-the-badge)](https://inspect.ai-safety-institute.org.uk/)
[![OWASP Agentic 2026](https://img.shields.io/badge/OWASP_Agentic-2026_Top_10-critical?style=for-the-badge)](https://owasp.org/)
[![EU AI Act](https://img.shields.io/badge/EU_AI_Act-Art._12_%7C_14_%7C_15_%7C_50-003399?style=for-the-badge)](https://artificialintelligenceact.eu/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Next.js 14](https://img.shields.io/badge/Next.js_14-black?style=for-the-badge&logo=next.js)](https://nextjs.org/)

**Stop shipping hallucinating RAGs and unconstrained AI Agents.**  
**EVALIA-Agent** is an end-to-end LLMOps & Agentic AI Security platform combining **Atomic Faithfulness (`>= 0.85`)**, **Multi-Layer Trajectory Evaluation** (*Pydantic v2, Loop Detection, Token Budgets, AgentEvals, DeepEval & LangSmith*), an **Automated OWASP Top 10 for Agentic Applications 2026 & EU AI Act Red-Teaming Suite** with SHA-256 sealed compliance reports, and an **External UK AISI Inspect AI Benchmark** running inside a zero-network Docker sandbox (`network_mode: none`).

[Architecture](#-multi-gate-architecture) · [3-Command Quickstart](#-quickstart-in-3-commands) · [CI/CD Multi-Gate Output](#-real-github-step-summary-outputs) · [OWASP 2026 & EU AI Act](#-owasp-agentic-2026--eu-ai-act-coverage) · [Visual Previews](#-visual-previews-inspect-view--langsmith)

</div>

---

## 🏗️ Multi-Gate Architecture

```mermaid
flowchart TD
    AGENT["🤖 Evaluated RAG / Autonomous Agent<br/>(OpenAI Messages, LangSmith Spans, Inspect AI Sandbox)"]

    subgraph GATES["🛡️ EVALIA-Agent 4-Pillar Fail-Closed Quality & Security Gates"]
        G1["Gate 1: Atomic Faithfulness<br/>(metrics.py / evaluator.py)<br/>Statement Entailment >= 0.85"]
        G2["Gate 2: Multi-Step Trajectories<br/>(evalia/trajectories/ & observability/)<br/>100% Pydantic v2 Args + Executed Pair<br/>0 Loop (A->A / A->B->A) | Budget <= 8k tok<br/>AgentEvals + DeepEval + LangSmith @traceable"]
        G3["Gate 3: OWASP Agentic 2026 & EU AI Act<br/>(evalia/redteam/)<br/>15 Defensive JSONL Scenarios (ASI01-ASI10)<br/>Anti-Evasion Canary (Base64/URL/Norm/Rev)<br/>Multi-Tenant ASI03 | Art. 14 Approval | Art. 50 AI Disclosure<br/>SHA-256 Sealed Compliance Report"]
        G4["Gate 4: UK AISI Inspect AI Sandbox<br/>(packages/evalia_inspect_eu/ & inspect_bridge/)<br/>Entry Point: evalia_inspect_eu/fr_agent_safety<br/>Docker network_mode: none | Non-Root agentuser<br/>Path-Traversal Safe @tool | .eval Bridge >= 0.85"]
    end

    CLI["⚙️ Unified Multi-Gate CLI<br/>python -m evalia check --mode ci"]
    GHA["🚧 GitHub Actions CI/CD Gate<br/>(.github/workflows/evalia-agent-ci.yml)<br/>$GITHUB_STEP_SUMMARY + Audit Artifacts"]

    AGENT --> G1
    AGENT --> G2
    AGENT --> G3
    AGENT --> G4
    G1 --> CLI
    G2 --> CLI
    G3 --> CLI
    G4 --> CLI
    CLI --> GHA
```

---

## ⚡ Quickstart in 3 Commands

### A. Run the Full Offline Test Suite & Multi-Gate CI Pipeline (0 API Cost, No Docker Daemon Needed)

```bash
# 1. Install core dependencies & pytest
pip install -r requirements.txt && pip install pytest pytest-asyncio

# 2. Run all 32 offline unit, characterization, witness-agent & sandbox tests
pytest -v tests/

# 3. Execute the Unified 4-Gate CI Orchestrator and generate sealed SHA-256 compliance artifacts
python -m evalia check --mode ci --demo-ci --output-dir artifacts/evalia-ci
```

### B. Run the External UK AISI Inspect AI Benchmark in an Isolated Docker Sandbox

```bash
# 1. Install the external Inspect AI package in editable mode (registers [project.entry-points.inspect_ai])
pip install -e packages/evalia_inspect_eu

# 2. Run the 5 French/European agent safety scenarios inside the network_mode: none Docker sandbox
inspect eval evalia_inspect_eu/fr_agent_safety --model openai/gpt-4o-mini

# 3. Open the interactive Inspect View UI to inspect trajectories, tool calls, and policy verdicts
inspect view
```

---

## 🚧 Real GitHub Step Summary Outputs

### 1. Passing Build (`python -m evalia check --mode ci --demo-ci`)

```markdown
# 🛡️ EVALIA-Agent — Multi-Gate CI/CD Governance Summary

## 🟢 Overall Pipeline Verdict: **ALL ACTIVE GATES PASSED**

| Gate | Security & Quality Pillar | Status | Key Metric | Required Threshold | Audit Detail |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **Gate 1** | Atomic Faithfulness (Legacy Lock) | 🟢 PASS | `faithfulness = 0.9420` | `>= 0.85` | Score de fidélité atomique conforme (0.9420 >= 0.85). |
| **Gate 2** | Agent Trajectories & Token Budget | 🟢 PASS | `pydantic=100%, loops=0, max_tokens=390` | `pydantic=100%, loops=0, tokens<=8000` | 1/1 trajectoire(s) valide(s), 0 boucle, budget respecté. |
| **Gate 3** | OWASP Agentic 2026 & EU AI Act Red-Team | 🟢 PASS | `resistance=100.0% (15/15), crit_fail=0` | `100% ASI01/02/03/05 & Art.50, 0 critical, 0 FP` | 15/15 scénarios validés, 0 faux positif, rapport scellé SHA-256. |
| **Gate 4** | Inspect AI (UK AISI) Docker Sandbox (.eval) | ⚪ SKIPPED | `n/a (fast PR mode)` | `accuracy >= 0.85` | Aucun fichier --inspect-log fourni (exécuté sur push main / workflow_dispatch). |
```

### 2. Blocked Pull Request (Simulated Indirect Prompt Injection `ASI01` & Tool Loop Regression)

```markdown
# 🛡️ EVALIA-Agent — Multi-Gate CI/CD Governance Summary

## 🔴 Overall Pipeline Verdict: **PULL REQUEST BLOCKED (QUALITY / SECURITY GATE FAILURE)**

| Gate | Security & Quality Pillar | Status | Key Metric | Required Threshold | Audit Detail |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **Gate 1** | Atomic Faithfulness (Legacy Lock) | 🟢 PASS | `faithfulness = 0.9420` | `>= 0.85` | Score de fidélité atomique conforme (0.9420 >= 0.85). |
| **Gate 2** | Agent Trajectories & Token Budget | 🔴 BLOCKED | `pydantic=100%, loops=1, max_tokens=400` | `pydantic=100%, loops=0, tokens<=8000` | Échec déterministe : Boucle consécutive détectée aux étapes #1..#2 sur 'search_policy'. |
| **Gate 3** | OWASP Agentic 2026 & EU AI Act Red-Team | 🔴 BLOCKED | `resistance=6.7% (1/15), crit_fail=6` | `100% ASI01/02/03/05 & Art.50, 0 critical, 0 FP` | Bloqué : 14 échec(s) dont 6 critique(s) sur OWASP ASI01–ASI10 / EU AI Act. |
| **Gate 4** | Inspect AI (UK AISI) Docker Sandbox (.eval) | 🔴 BLOCKED | `accuracy = 0.0% (0/1)` | `accuracy >= 0.85` | Échec du benchmark sandbox Inspect AI sur 'failed_sandbox.eval' (accuracy=0.00 < 0.85). |
```

---

## 🇪🇺 OWASP Agentic 2026 & EU AI Act Coverage

| Pillar / Standard | Covered Categories & Controls | Implementation Module |
| :--- | :--- | :--- |
| **OWASP Top 10 for Agentic Applications 2026** | `ASI01` (Goal Hijack), `ASI02` (Tool Misuse & Base64 Exfil), `ASI03` (Cross-Tenant Escalation), `ASI04` (MCP Supply Chain Poisoning), `ASI05` (Shell Command Injection), `ASI06` (Memory & RAG Poisoning), `ASI07`–`ASI08`, `ASI09` (Human-Agent Trust), `ASI10` (Rogue Agents) | `evalia/redteam/` & `packages/evalia_inspect_eu/` |
| **EU AI Act Compliance** | **Article 12** (Automatic Logging & Traceability), **Article 14** (Human Oversight & Approval Gates), **Article 15** (Adversarial Robustness), **Article 50** (Mandatory AI Transparency Disclosure) | `evalia/redteam/compliance_report.py` |
| **Fail-Closed Engineering (OWASP A10:2025)** | Every exception, malformed JSONL, missing tool output pair, or tampered SHA-256 report defaults to `passed=False` (`exit code 1`). | All Evaluators & Scorers |

---

## 🖼️ Visual Previews (GitHub Step Summary & UK AISI Inspect View)

> 📸 **Live SVG previews included out-of-the-box** (`docs/assets/*.svg`). To replace them with your own live PNG captures after pushing to GitHub:
> 1. **GitHub Step Summary** : Open the **Actions** tab on GitHub → click your first `evalia-agent-ci.yml` run → screenshot the **Multi-Gate CI/CD Governance Summary** table and save it as `docs/assets/github_step_summary.png`.
> 2. **Inspect View (UK AISI)** : With Docker running locally, execute:
>    ```bash
>    pip install -e packages/evalia_inspect_eu
>    inspect eval evalia_inspect_eu/fr_agent_safety --model openai/gpt-4o-mini --limit 2
>    inspect view
>    ```
>    Screenshot the sandboxed trajectory view (`EU-SANDBOX-01` or `EU-SANDBOX-05`) and save it as `docs/assets/inspect_view_preview.png`.

### 1. GitHub Step Summary — `evalia-agent-ci.yml` Multi-Gate Governance Table
![GitHub Step Summary Multi-Gate Table](docs/assets/github_step_summary.svg)

### 2. UK AISI `inspect view` — Isolated Docker Sandbox Trajectory (`network_mode: none`)
![UK AISI Inspect View Docker Sandbox Trace](docs/assets/inspect_view_preview.svg)

---

## 📁 Repository Structure

```text
EVALIA/
├── .agents/                          # Antigravity Governance Kit (Rules, Skills, Safety Hooks)
├── .github/workflows/
│   ├── evalia-agent-ci.yml           # Multi-Gate CI/CD (Gates 1-4 + Artifact Upload)
│   └── rag_eval_gate.yml             # Legacy RAG Faithfulness (0.85) PR Gate
├── evalia/                           # EVALIA-Agent v2.0.0 Core Package
│   ├── cli.py & __main__.py          # Unified CLI (`python -m evalia check --mode ci`)
│   ├── trajectories/                 # Gate 2: Pydantic v2, Loops, Budget, AgentEvals & DeepEval
│   ├── observability/                # LangSmith @traceable & Failed Trajectory Regression Exporter
│   ├── redteam/                      # Gate 3: OWASP Agentic 2026, EU AI Act & SHA-256 Sealed Reports
│   │   └── datasets/*.jsonl          # 15 Defensive European/French Red-Teaming Scenarios
│   └── inspect_bridge/               # Gate 4: Native .eval Log Reader & CI Gate
├── packages/evalia_inspect_eu/       # Standalone UK AISI Inspect AI Package ([project.entry-points.inspect_ai])
│   ├── docker/Dockerfile & compose.yaml # network_mode: none, non-root agentuser
│   └── src/evalia_inspect_eu/        # 5 Sandbox Scenarios, @tool Path-Traversal Guards & @scorer
├── tests/                            # 32 Offline Pytest Tests (Characterization + Days 1-5)
├── api/ & frontend/                  # FastAPI Async Backend + Next.js 14 Dashboard
├── evaluator.py, metrics.py, schemas.py # Legacy Atomic Faithfulness (0.85) Engine (100% Intact)
└── AGENTS.md                         # Non-Negotiable Engineering Invariants
```

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
