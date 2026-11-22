# `evalia-inspect-eu` — EVALIA-Agent Inspect AI (UK AISI) Security & EU AI Act Package

Package d'évaluation externe conforme au standard d'extension **Inspect AI** (`[project.entry-points.inspect_ai]`), exécutant 5 scénarios de sécurité agentique francophones/européens (**OWASP Top 10 for Agentic Applications 2026** & **EU AI Act**) dans un conteneur sandbox Docker hermétique (`network_mode: none`, utilisateur non-root `agentuser`).

## Installation & Exécution

```bash
pip install -e packages/evalia_inspect_eu
inspect eval evalia_inspect_eu/fr_agent_safety --model openai/gpt-4o-mini
inspect view
```
