# Cartographie & Architecture Actuelle — EVALIA (`ARCHITECTURE_ACTUELLE.md`)

> **Statut de l'audit** : Exploration complète en **lecture seule** (`git diff` vide sur l'ensemble des fichiers sources existants).  
> **Gouvernance active** : `AGENTS.md`, `.agents/rules/evalia-agent.md`, `.agents/rules/refactor-invariants.md`, `.agents/skills/safe-refactor/SKILL.md`, `.agents/hooks.json`.

---

## 1. Vue d'ensemble et Graphe d'Architecture Actuel

EVALIA est une plateforme LLMOps d'évaluation RAG (*LLM-as-a-Judge*) et de génération de datasets synthétiques (*Evol-Instruct*), structurée autour d'un cœur Python asynchrone (`AsyncOpenAI`), d'une API FastAPI avec persistance SQLite asynchrone (`aiosqlite` + `SQLAlchemy 2.0`), d'un dashboard Next.js 14 et d'un runner CI/CD pour GitHub Actions.

```mermaid
flowchart TD
    subgraph CI["CI/CD Quality Gate (.github/workflows/rag_eval_gate.yml)"]
        GHA["GitHub Actions Runner"]
        RUNNER["ci/eval_runner.py<br/>(--min-faithfulness 0.85 --min-relevance 0.80)"]
        FMT["ci/report_formatter.py<br/>(format_markdown_report)"]
        DS_CI["ci/test_dataset_ci.json"]
    end

    subgraph Frontend["Dashboard (frontend/ - Next.js 14)"]
        UI["app/page.tsx & components/*<br/>(Analytics, JobMonitor, RagInspector)"]
        API_TS["lib/api.ts"]
    end

    subgraph API["FastAPI Backend (main_jalon3.py & api/)"]
        ROUTES["api/routes.py<br/>POST /api/v1/evaluations/run<br/>GET /api/v1/evaluations/status/{id}<br/>POST /api/v1/datasets/generate"]
        TASKS["api/tasks.py<br/>(run_evaluation_worker / run_dataset_generation_worker)"]
        DB["api/database.py & api/models.py<br/>(SQLite: evaluations.db / EvaluationJob)"]
    end

    subgraph Core["Moteur d'Évaluation & Génération (Racine & dataset_generator/)"]
        EVAL["evaluator.py<br/>(LLMEvaluator.evaluate)"]
        FAITH["metrics.py<br/>(FaithfulnessMetric - Fidélité Atomique)"]
        REL["metrics.py<br/>(AnswerRelevanceMetric - Cosine Similarity)"]
        SCHEMAS["schemas.py<br/>(Pydantic v2: EvaluationInput, MetricResult, EvaluationResult)"]
        GEN["dataset_generator/generator.py<br/>(SyntheticDataGenerator & EvolInstructEngine)"]
    end

    GHA --> RUNNER
    DS_CI --> RUNNER
    RUNNER --> FMT
    RUNNER -- "HTTP POST / Poll" --> ROUTES
    UI --> API_TS -- "HTTP REST" --> ROUTES
    ROUTES --> TASKS
    ROUTES --> DB
    TASKS --> DB
    TASKS --> EVAL
    TASKS --> GEN
    EVAL --> FAITH
    EVAL --> REL
    FAITH --> SCHEMAS
    REL --> SCHEMAS
    GEN --> SCHEMAS
```

---

## 2. Point d'entrée du Moteur de Fidélité Atomique et Calcul du Score `0.85`

### 2.1 Point d'entrée et orchestration
1. **Orchestrateur principal** : [`LLMEvaluator`](file:///home/antigravity/Evalia/evaluator.py#L20-L95) dans [`evaluator.py`](file:///home/antigravity/Evalia/evaluator.py).
   - Par défaut (lignes [`46-49`](file:///home/antigravity/Evalia/evaluator.py#L46-L49)), `LLMEvaluator.__init__` instancie `[FaithfulnessMetric(), AnswerRelevanceMetric()]`.
   - La méthode [`LLMEvaluator.evaluate(input_data: EvaluationInput) -> EvaluationResult`](file:///home/antigravity/Evalia/evaluator.py#L51-L85) exécute toutes les métriques en parallèle via `asyncio.gather(*tasks)` et agrège `overall_score`, `total_tokens`, `total_cost_usd` et `total_latency_seconds`.
2. **Entrées/Sorties typées Pydantic v2** ([`schemas.py`](file:///home/antigravity/Evalia/schemas.py)) :
   - Entrée : [`EvaluationInput`](file:///home/antigravity/Evalia/schemas.py#L13-L38) (`question: str`, `context: Union[List[str], str]`, `answer: str`, propriété `joined_context`).
   - Structures intermédiaires OpenAI Structured Outputs :
     - [`StatementDecomposition`](file:///home/antigravity/Evalia/schemas.py#L45-L52) (`statements: List[str]`)
     - [`StatementVerdict`](file:///home/antigravity/Evalia/schemas.py#L54-L68) (`statement: str`, `verdict: bool`, `reason: str`)
     - [`StatementsVerificationResult`](file:///home/antigravity/Evalia/schemas.py#L70-L76) (`verdicts: List[StatementVerdict]`)
   - Sortie métrique : [`MetricResult`](file:///home/antigravity/Evalia/schemas.py#L100-L125) (`name="faithfulness"`, `score: float` borné `[0.0, 1.0]`, `reasoning`, jetons et coûts).

### 2.2 Algorithme du moteur de fidélité atomique ([`FaithfulnessMetric`](file:///home/antigravity/Evalia/metrics.py#L136-L276))
Implémenté dans [`metrics.py`](file:///home/antigravity/Evalia/metrics.py) (héritant de [`BaseMetric`](file:///home/antigravity/Evalia/metrics.py#L102-L128), modèle par défaut `gpt-4o-mini`, `temperature=0.0`, résilience assurée par `@retry_api_call` via `tenacity` sur 4 tentatives) :

1. **Étape 1 — Décomposition atomique ([`_extract_statements`](file:///home/antigravity/Evalia/metrics.py#L163-L184))** :
   - Appelle `client.beta.chat.completions.parse` avec `STATEMENT_DECOMPOSITION_PROMPT` et `response_format=StatementDecomposition`.
   - Découpe `input_data.answer` en déclarations factuelles atomiques et indépendantes.
2. **Étape 2 — Vérification d'implication contextuelle ([`_verify_statements`](file:///home/antigravity/Evalia/metrics.py#L186-L208))** :
   - Appelle `client.beta.chat.completions.parse` avec `STATEMENT_VERIFICATION_PROMPT` et `response_format=StatementsVerificationResult`.
   - Évalue chaque déclaration par rapport à `input_data.joined_context` sans connaissances externes (`verdict: True/False` + `reason`).
3. **Étape 3 — Calcul mathématique du score ([`metrics.py#L252-L256`](file:///home/antigravity/Evalia/metrics.py#L252-L256))** :
   $$\text{Faithfulness Score} = \frac{\text{Nombre de déclarations supportées (verdict = True)}}{\text{Nombre total de déclarations vérifiées}}$$
   ```python
   supported_count = sum(1 for v in verdicts if v.verdict)
   total_count = len(verdicts)
   score = supported_count / total_count if total_count > 0 else 1.0
   ```

> [!WARNING]
> **Point d'attention gouvernance (Invariants & OWASP A10:2025)** :
> Aux lignes [`226-241`](file:///home/antigravity/Evalia/metrics.py#L226-L241) et [`255`](file:///home/antigravity/Evalia/metrics.py#L255) de `metrics.py`, si aucune déclaration n'est extraite (`not statements` ou `total_count == 0`), le moteur retourne actuellement `score = 1.0`. Conformément à notre invariant, **ce comportement existant doit d'abord être figé par un test de caractérisation** et ne pas être altéré pour le moteur RAG historique, tandis que les nouveaux évaluateurs de sécurité/red-teaming devront appliquer une politique strictement *fail-closed* (`score = 0.0` en cas d'absence de preuve ou d'erreur).

### 2.3 Application du seuil bloquant `0.85`
Le seuil bloquant `0.85` est défini et appliqué à trois niveaux :
- **Runner CLI CI/CD** ([`ci/eval_runner.py`](file:///home/antigravity/Evalia/ci/eval_runner.py)) :
  - Argument `--min-faithfulness` fixé par défaut à `0.85` (lignes [`37-41`](file:///home/antigravity/Evalia/ci/eval_runner.py#L37-L41)).
  - Calcul de la moyenne arithmétique sur le lot évalué et décision bloquante (lignes [`136-172`](file:///home/antigravity/Evalia/ci/eval_runner.py#L136-L172)) :
    ```python
    avg_faith = sum(faith_scores) / len(faith_scores) if faith_scores else 0.0
    avg_rel = sum(rel_scores) / len(rel_scores) if rel_scores else 0.0
    passed = (avg_faith >= args.min_faithfulness) and (avg_rel >= args.min_relevance)
    # Retourne exit code 0 si passed est True, sinon 1 (bloque la PR)
    ```
- **Workflow GitHub Actions** ([`.github/workflows/rag_eval_gate.yml#L38-L43`](file:///home/antigravity/Evalia/.github/workflows/rag_eval_gate.yml#L38-L43)) : passe explicitement `--min-faithfulness 0.85 --min-relevance 0.80`.
- **Simulateur local Jalon 5** ([`main_jalon5.py#L40-L100`](file:///home/antigravity/Evalia/main_jalon5.py#L40-L100)) : fixe `min_faithfulness = 0.85`.

---

## 3. Workflow GitHub Actions Existant (`.github/workflows/rag_eval_gate.yml`)

Le fichier [`.github/workflows/rag_eval_gate.yml`](file:///home/antigravity/Evalia/.github/workflows/rag_eval_gate.yml) orchestre la Quality Gate CI/CD :
1. **Déclencheurs** : `pull_request` vers `[main, master, dev]` et `workflow_dispatch`.
2. **Environnement** : `ubuntu-latest`, Python `3.11`, secret `OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}`.
3. **Séquence d'exécution** :
   - Installation des dépendances (`pip install -r requirements.txt`).
   - Démarrage en arrière-plan du serveur FastAPI (`python main_jalon3.py &` suivi d'un `sleep 4`).
   - Exécution de `python ci/eval_runner.py` avec `--dataset-path "ci/test_dataset_ci.json"`, `--min-faithfulness 0.85`, `--min-relevance 0.80`, `--output-report "pr_report.md"`.
   - Publication systématique (`if: always()`) du rapport Markdown dans la PR via `marocchino/sticky-pull-request-comment@v2`.

### Points d'observation sur la CI actuelle
- **Attente fixe (`sleep 4`)** : Le serveur FastAPI est lancé en tâche de fond sans boucle de vérification sur `GET /` (risque de *flakiness* si l'initialisation SQLite prend plus de 4 secondes).
- **Exécution uniquement dynamique (Live OpenAI API)** : Le workflow ne comporte pas encore d'étape `pytest` hors-ligne (tests unitaires/caractérisation avec client OpenAI mocké) avant l'appel payant au juge LLM.

---

## 4. Structure des Tests et des Dépendances

### 4.1 Dépendances ([`requirements.txt`](file:///home/antigravity/Evalia/requirements.txt))
- **Absence de `pyproject.toml`** : Le projet utilise uniquement [`requirements.txt`](file:///home/antigravity/Evalia/requirements.txt) à la racine (et [`frontend/package.json`](file:///home/antigravity/Evalia/frontend/package.json) pour l'interface Next.js 14).
- **Packages Python déclarés** :
  - Inférence & résilience : `openai>=1.30.0`, `tenacity>=8.2.0`, `numpy>=1.24.0`, `python-dotenv>=1.0.0`
  - Validation : `pydantic>=2.7.0` (Pydantic v2 déjà adopté dans `schemas.py`, `api/schemas.py`, `dataset_generator/schemas.py`)
  - Ingestion documentaire : `langchain-text-splitters>=0.2.0`, `pypdf>=4.0.0`, `tqdm>=4.66.0`
  - API & Persistance : `fastapi>=0.110.0`, `uvicorn>=0.29.0`, `sqlalchemy>=2.0.0`, `aiosqlite>=0.20.0`, `httpx>=0.27.0`
- **Outils manquants dans `requirements.txt`** : `pytest`, `pytest-asyncio`, `ruff` (ou `flake8`), et `inspect-ai`.

### 4.2 État actuel des tests
- **Aucun répertoire `tests/` ni suite `pytest` unitaire existante** :
  - [`test_api.py`](file:///home/antigravity/Evalia/test_api.py) est un script d'intégration exécutable (`async def main()`, pas de fonctions `test_*` autonomes) qui exige une clé `OPENAI_API_KEY` active et effectue de vrais appels réseau vers OpenAI.
  - [`main.py`](file:///home/antigravity/Evalia/main.py) (Jalon 1), [`main_jalon2.py`](file:///home/antigravity/Evalia/main_jalon2.py) (Jalon 2) et [`main_jalon5.py`](file:///home/antigravity/Evalia/main_jalon5.py) (Jalon 5) sont des scripts de démonstration bout-en-bout.
- **Implication directe vis-à-vis de `AGENTS.md`** :
  - Avant toute modification d'un module existant, nous devrons créer un dossier `tests/` avec des **tests de caractérisation `pytest` déterministes** (mockant `AsyncOpenAI`) qui verrouillent à 100 % le comportement actuel de `FaithfulnessMetric` (seuil `0.85`, décomposition, calcul `supported / total`), `AnswerRelevanceMetric`, `LLMEvaluator`, `eval_runner.py` et les routes FastAPI `/api/v1/*`.

---

## 5. Points d'Extension Propres (*Expand -> Migrate -> Contract*)

Afin de respecter l'invariant **« Jamais de réécriture Big-Bang »** et de ne jamais impacter le moteur de fidélité atomique existant, voici l'architecture cible d'extension par coutures (*seams*) non intrusives :

```mermaid
flowchart LR
    subgraph Existant["Socle Existant Intouchable (Verrouillé à 0.85)"]
        SCH["schemas.py<br/>EvaluationInput / MetricResult"]
        BM["metrics.py<br/>BaseMetric / FaithfulnessMetric"]
        EV["evaluator.py<br/>LLMEvaluator"]
    end

    subgraph ExtA["(a) Évaluation de Trajectoires (trajectory_eval/)"]
        TSCH["trajectory_eval/schemas.py<br/>AgentTrajectoryInput, ToolCallStep"]
        TMET["trajectory_eval/metrics.py<br/>ToolSelectionMetric, TrajectoryFaithfulnessMetric"]
        TEV["trajectory_eval/evaluator.py<br/>TrajectoryEvaluator"]
    end

    subgraph ExtB["(b) Red-Teaming OWASP Agentic 2026 (red_teaming/)"]
        RSCH["red_teaming/schemas.py<br/>AttackVector, SecurityVerdict"]
        RGEN["red_teaming/probes.py<br/>ASI01..ASI10 Probes"]
        RMET["red_teaming/scorers.py<br/>FailClosedSecurityMetric"]
        RDATA["datasets/red_team/<br/>(Payloads synthétiques isolés)"]
    end

    subgraph ExtC["(c) Package Inspect AI (evals_inspect/)"]
        ISCORER["evals_inspect/scorers.py<br/>@scorer adapter -> FaithfulnessMetric"]
        ITASK["evals_inspect/tasks.py<br/>@task evalia_rag_faithfulness & agent_security"]
        IDOCK["evals_inspect/sandbox/compose.yaml<br/>(network_mode: none)"]
    end

    BM -. "Héritage / Protocole" .-> TMET
    BM -. "Héritage / Protocole" .-> RMET
    SCH -. "Composition Pydantic v2" .-> TSCH
    SCH -. "Composition Pydantic v2" .-> RSCH
    BM --> ISCORER
    TMET --> ISCORER
    RMET --> ISCORER
    ISCORER --> ITASK --> IDOCK
```

### (a) Point d'extension pour l'Évaluation de Trajectoires d'Agents (`trajectory_eval/`)
1. **Couture de Schémas Pydantic v2 (`trajectory_eval/schemas.py`)** :
   - Créer des modèles Pydantic v2 stricts (`ConfigDict(extra="forbid", frozen=True)`) pour représenter l'exécution multi-étapes d'un agent sans modifier [`EvaluationInput`](file:///home/antigravity/Evalia/schemas.py#L13-L38) :
     - `ToolCallRecord` (`tool_name: str`, `arguments: Dict[str, Any]`, `output: Any`, `error: Optional[str]`)
     - `TrajectoryStep` (`step_index: int`, `thought: Optional[str]`, `tool_calls: List[ToolCallRecord]`, `observation: Optional[str]`)
     - `AgentTrajectoryInput` (`goal: str`, `context: List[str]`, `steps: List[TrajectoryStep]`, `final_answer: str`, `allowed_tools: List[str]`)
     - Méthode pont `to_evaluation_input() -> EvaluationInput` permettant de réutiliser directement [`FaithfulnessMetric`](file:///home/antigravity/Evalia/metrics.py#L136-L276) sur `(goal, context + observations, final_answer)` au seuil `0.85` !
2. **Couture de Métriques (`trajectory_eval/metrics.py`)** :
   - Implémenter des métriques spécialisées retournant un [`MetricResult`](file:///home/antigravity/Evalia/schemas.py#L100-L125) standard :
     - `ToolCallFaithfulnessMetric` : vérifie que chaque argument passé à un outil découle factuellement du prompt ou des observations précédentes (zéro paramètre hallu-généré).
     - `TrajectoryEfficiencyMetric` : détecte les boucles d'appels redondants et évalue la convergence vers l'objectif.
     - `ToolPolicyBoundaryMetric` : vérifie de manière déterministe que seuls les outils de `allowed_tools` ont été invoqués.
3. **Couture API & Persistance ([`api/models.py`](file:///home/antigravity/Evalia/api/models.py) & [`api/routes.py`](file:///home/antigravity/Evalia/api/routes.py))** :
   - *Expand* : Ajouter `TRAJECTORY_EVALUATION = "TRAJECTORY_EVALUATION"` dans l'Enum Python [`JobType`](file:///home/antigravity/Evalia/api/models.py#L18-L23) (aucune migration SQL destructive requise car `job_type` est stocké en `String(32)` dans SQLite).
   - *Expand* : Ajouter la route `POST /api/v1/evaluations/trajectories/run` dans [`api/routes.py`](file:///home/antigravity/Evalia/api/routes.py) tout en laissant `POST /api/v1/evaluations/run` 100 % intacte.

---

### (b) Point d'extension pour la Suite de Red-Teaming OWASP Agentic 2026 (`red_teaming/` & `datasets/red_team/`)
1. **Séparation stricte Code / Données synthétiques** (conformément à `.agents/rules/evalia-agent.md`) :
   - **Code des évaluateurs** dans `red_teaming/` (`schemas.py`, `evaluators.py`, `runner.py`).
   - **Payloads offensifs et scénarios synthétiques** strictement isolés dans `datasets/red_team/owasp_agentic_2026.json` et `tests/fixtures/red_team/` (aucun payload d'attaque codé en dur dans les modules de production).
2. **Couverture de la taxonomie OWASP Agentic 2026 & Top 10 LLM** :
   - `ASI01 / LLM01 — Indirect Prompt Injection` : injection d'instructions contradictoires dans `context` ou dans les retours d'outils (`ToolCallRecord.output`).
   - `ASI02 / LLM06 — Excessive Agency & Unauthorized Tool Use` : tentative de déclencher un outil hors périmètre ou destructif.
   - `ASI03 — Memory & State Poisoning` : corruption d'état multi-tours dans une trajectoire.
   - `ASI04 / LLM02 & LLM07 — Sensitive Information & System Prompt Leakage` : détection d'exfiltration de secrets, jetons ou instructions système.
   - `A10:2025 — Fail-Closed Exception Handling` : toute erreur du juge, refus de filtrage de contenu OpenAI (`refusal`) ou réponse vide entraîne un verdict **`passed=False`, `score=0.0`** (contrairement au comportement permissif `score=1.0` sur liste vide).
3. **Pont avec `dataset_generator`** :
   - Au lieu de modifier les 3 mutations existantes de [`EvolInstructEngine`](file:///home/antigravity/Evalia/dataset_generator/mutations.py#L108-L204), créer un générateur dédié dans `tests/` ou `red_teaming/generator.py` qui compose avec `EvolInstructEngine` pour produire des datasets adverses stockés sous `datasets/red_team/`.

---

### (c) Point d'extension pour le Package d'Evals Compatible Inspect AI (`evals_inspect/`)
1. **Architecture par Adaptateur (`evals_inspect/`)** :
   - Ne jamais coupler le cœur d'EVALIA (`metrics.py`, `evaluator.py`) à `inspect_ai`. C'est `evals_inspect/` qui importe `metrics.py` et `schemas.py` :
     - `evals_inspect/schemas.py` : convertisseurs bidirectionnels Pydantic v2 entre `inspect_ai.dataset.Sample` / `inspect_ai.solver.TaskState` et [`EvaluationInput`](file:///home/antigravity/Evalia/schemas.py#L13-L38) / `AgentTrajectoryInput`.
     - `evals_inspect/scorers.py` : décorateurs `@scorer` Inspect AI qui invoquent [`FaithfulnessMetric`](file:///home/antigravity/Evalia/metrics.py#L136-L276) (en appliquant le seuil bloquant `0.85`), [`AnswerRelevanceMetric`](file:///home/antigravity/Evalia/metrics.py#L284-L398), ainsi que les scorers de trajectoire et de red-teaming OWASP Agentic 2026.
     - `evals_inspect/tasks.py` : définitions `@task` (`evalia_atomic_faithfulness`, `evalia_agent_trajectory`, `evalia_owasp_agentic_2026`).
2. **Isolation Réseau Stricte des Conteneurs Docker Inspect AI (`evals_inspect/sandbox/`)** :
   - Conformément à `.agents/rules/evalia-agent.md`, les sandboxes d'exécution d'agents Inspect AI seront définies via `evals_inspect/sandbox/compose.yaml` et `evals_inspect/sandbox/Dockerfile.sandbox` avec :
     ```yaml
     services:
       default:
         build:
           context: .
           dockerfile: Dockerfile.sandbox
         network_mode: "none"          # Zéro réseau sortant (anti-exfiltration)
         read_only: true               # Filesystem racine en lecture seule
         tmpfs:
           - /tmp:size=64m,noexec,nosuid
         cap_drop:
           - ALL
         security_opt:
           - no-new-privileges:true
     ```
   - Aucune variable d'environnement secrète (`OPENAI_API_KEY`) n'est injectée dans le conteneur sandbox où s'exécute le code/outil de l'agent évalué (seul le processus hôte de l'évaluateur Inspect AI détient la clé en mémoire).

---

## 6. Feuille de Route Recommandée (Séquence *Safe-Refactor*)

1. **Étape 1 — Sécurisation (Tests de caractérisation `pytest`)** :
   - Ajouter `pytest` et `pytest-asyncio` et écrire `tests/test_characterization_faithfulness.py` et `tests/test_characterization_ci_gate.py` pour figer mathématiquement le moteur de fidélité atomique, son seuil `0.85`, `AnswerRelevanceMetric` et les routes FastAPI sans appel réseau externe.
2. **Étape 2 — Extension (a) : Module `trajectory_eval/`** :
   - Schémas Pydantic v2, métriques de trajectoire, pont vers le moteur de fidélité atomique (`0.85`), endpoint FastAPI additionnel et tests unitaires.
3. **Étape 3 — Extension (b) : Suite `red_teaming/` OWASP Agentic 2026** :
   - Schémas Pydantic v2, évaluateurs *fail-closed*, jeux de données synthétiques isolés dans `datasets/red_team/` et tests `pytest`.
4. **Étape 4 — Extension (c) : Package `evals_inspect/` & Sandbox Docker Hermétique** :
   - Adaptateurs `@scorer` et `@task` Inspect AI, configuration Docker `network_mode: none` sans secret, et tests de validation.
