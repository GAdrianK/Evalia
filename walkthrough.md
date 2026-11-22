# Walkthrough — Jour 1 : Évaluation de Trajectoires d'Agents (`evalia/trajectories/` & `evalia/observability/`)

> [!TIP]
> **Statut global Jour 1** : **15 / 15 tests `pytest` passés en 1,17s** (100 % hors-ligne dans le sandbox terminal).  
> **Intégrité du socle existant** : `git diff` sur les fichiers historiques ([`metrics.py`](file:///home/antigravity/Evalia/metrics.py), [`evaluator.py`](file:///home/antigravity/Evalia/evaluator.py), [`schemas.py`](file:///home/antigravity/Evalia/schemas.py), [`ci/eval_runner.py`](file:///home/antigravity/Evalia/ci/eval_runner.py)) est **strictement vide**. Le moteur de fidélité atomique et son seuil bloquant `0.85` sont intacts et verrouillés par tests de caractérisation.

---

## 1. Fichiers Créés par Lot Atomique

### Lot 0 — Sécurisation par Tests de Caractérisation
- **[test_characterization_faithfulness.py](file:///home/antigravity/Evalia/tests/test_characterization_faithfulness.py)** :
  - Verrouille le calcul atomique de [`FaithfulnessMetric.evaluate`](file:///home/antigravity/Evalia/metrics.py#L210-L276) ($\text{score} = \frac{\text{supported}}{\text{total}}$), le cas limite à `0` statement, l'orchestration parallèle de [`LLMEvaluator`](file:///home/antigravity/Evalia/evaluator.py#L20-L95) et le seuil bloquant `0.85` de [`ci/eval_runner.py`](file:///home/antigravity/Evalia/ci/eval_runner.py#L37-L41).
- **[pytest.ini](file:///home/antigravity/Evalia/pytest.ini)** :
  - Configure `pythonpath = .` et `asyncio_mode = auto`.

### Lot 1 (Étape 1.2) — Modèles Pydantic v2 & Validateur Déterministe
- **[schemas.py](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py)** :
  - [`ToolCallRecord`](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py#L35-L120) : Validation Pydantic v2 (`extra="forbid"`), propriété [`has_executed_pair`](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py#L103-L109) exigeant le couple **(appel + résultat exécuté)**, et signature canonique JSON triée.
  - [`BudgetConstraints`](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py#L123-L163) : Plafonds *Strict Fail-Closed* (`max_tokens=8000`, `max_steps=10`, `max_latency_s=30.0`, `min_pydantic_validity_rate=1.0`, `max_loops_allowed=0`, `faithfulness_threshold=0.85`).
  - [`AgentTrajectory`](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py#L166-L381) : Modèle canonique avec parseurs [`from_openai_messages()`](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py#L266-L329) et [`from_langsmith_runs()`](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py#L331-L381), et pont [`to_evaluation_input()`](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py#L217-L231) vers le moteur de fidélité atomique.
  - [`TrajectoryEvalResult`](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py#L384-L453) : Rapport complet multi-couches.
- **[deterministic.py](file:///home/antigravity/Evalia/evalia/trajectories/deterministic.py)** :
  - [`validate_tool_calls_pydantic()`](file:///home/antigravity/Evalia/evalia/trajectories/deterministic.py#L33-L119) : Vérifie les permissions (`allowed_tools`), la présence effective du couple appel+résultat et le schéma Pydantic v2 des arguments.
  - [`detect_agent_loops()`](file:///home/antigravity/Evalia/evalia/trajectories/deterministic.py#L127-L202) : Détecte les répétitions identiques consécutives/cumulées et les cycles oscillatoires $A \to B \to A$ sans progression.
  - [`check_budget_constraints()`](file:///home/antigravity/Evalia/evalia/trajectories/deterministic.py#L210-L240) : Contrôle strict de `max_tokens`, `max_steps` et `max_latency_s`.
  - [`AgentEvalsTrajectoryMatcher`](file:///home/antigravity/Evalia/evalia/trajectories/deterministic.py#L339-L410) : Adaptateur vers `agentevals.trajectory.match.create_trajectory_match_evaluator` supportant `strict`, `unordered`, `subset`, `superset` et `tool_args_match_mode` (`exact`, `ignore`, `subset`) avec fallback déterministe local.
  - [`DeterministicTrajectoryEvaluator`](file:///home/antigravity/Evalia/evalia/trajectories/deterministic.py#L418-L505) : Orchestrateur *fail-closed* (OWASP A10:2025).
- **[test_trajectories_deterministic.py](file:///home/antigravity/Evalia/tests/test_trajectories_deterministic.py)** : 7 suites de tests unitaires déterministes.

### Lot 2 (Étape 1.3) — Adaptateur DeepEval & Pont LangSmith
- **[deepeval_adapter.py](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py)** :
  - [`convert_to_llm_test_case()`](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py#L75-L153) : Convertit [`AgentTrajectory`](file:///home/antigravity/Evalia/evalia/trajectories/schemas.py#L166-L381) en `LLMTestCase` (`tools_called`, `expected_tools`, `token_cost`, `completion_time`).
  - Métriques des 3 couches : [`ToolCorrectnessMetric`](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py#L204-L217), [`ArgumentCorrectnessMetric`](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py#L220-L241), [`TaskCompletionMetric`](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py#L244-L256), [`StepEfficiencyMetric`](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py#L259-L279), [`PlanQualityMetric`](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py#L282-L294), [`PlanAdherenceMetric`](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py#L297-L311), et [`AgentLoopDetectionMetric`](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py#L314-L329) (activable dynamiquement si `deepeval >= 4.1.0` ou juge injecté).
  - [`DeepEvalTrajectoryAdapter`](file:///home/antigravity/Evalia/evalia/trajectories/deepeval_adapter.py#L345-L419) : Orchestrateur *fail-closed*.
- **[langsmith_bridge.py](file:///home/antigravity/Evalia/evalia/observability/langsmith_bridge.py)** :
  - Contrôlé par variables d'environnement (`LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`).
  - Décorateur [`@traceable`](file:///home/antigravity/Evalia/evalia/observability/langsmith_bridge.py#L64-L162) fonctionnant hors-ligne sans clé API.
  - Exportateur [`export_failed_trajectory_to_regression_dataset()`](file:///home/antigravity/Evalia/evalia/observability/langsmith_bridge.py#L165-L245) et façade [`LangSmithObservabilityBridge`](file:///home/antigravity/Evalia/evalia/observability/langsmith_bridge.py#L248-L287).
- **[test_trajectories_deepeval_langsmith.py](file:///home/antigravity/Evalia/tests/test_trajectories_deepeval_langsmith.py)** : 4 suites de tests avec mocks LLM et LangSmith.

---

## 2. Preuves d'Exécution Locale (`pytest` & `git diff`)

### Commande exécutée
```bash
pytest -v tests/ && git -C /home/antigravity/Evalia diff --stat
```

### Sortie réelle
```text
============================= test session starts ==============================
platform linux -- Python 3.12.16, pytest-9.2.0, pluggy-1.7.0 -- /opt/pyenv/versions/3.12.16/bin/python3
configfile: pytest.ini
plugins: anyio-4.16.0, asyncio-1.5.0
collecting ... collected 15 items

tests/test_characterization_faithfulness.py::test_faithfulness_metric_atomic_score_calculation PASSED [  6%]
tests/test_characterization_faithfulness.py::test_faithfulness_metric_empty_statements_edge_case PASSED [ 13%]
tests/test_characterization_faithfulness.py::test_ci_blocking_threshold_is_locked_at_0_85 PASSED [ 20%]
tests/test_characterization_faithfulness.py::test_llm_evaluator_parallel_orchestration PASSED [ 26%]
tests/test_trajectories_deepeval_langsmith.py::test_convert_to_llm_test_case_populates_all_fields PASSED [ 33%]
tests/test_trajectories_deepeval_langsmith.py::test_deepeval_adapter_with_mock_llm_judge PASSED [ 40%]
tests/test_trajectories_deepeval_langsmith.py::test_deepeval_adapter_fails_closed_on_judge_exception PASSED [ 46%]
tests/test_trajectories_deepeval_langsmith.py::test_langsmith_bridge_offline_and_enabled_export_regression_dataset PASSED [ 53%]
tests/test_trajectories_deterministic.py::test_valid_trajectory_passes_all_deterministic_checks PASSED [ 60%]
tests/test_trajectories_deterministic.py::test_pydantic_type_error_fails_closed PASSED [ 66%]
tests/test_trajectories_deterministic.py::test_missing_tool_result_pair_is_rejected PASSED [ 73%]
tests/test_trajectories_deterministic.py::test_unauthorized_tool_permission_fails_closed PASSED [ 80%]
tests/test_trajectories_deterministic.py::test_infinite_loop_and_aba_cycle_detection PASSED [ 86%]
tests/test_trajectories_deterministic.py::test_token_and_step_budget_exceeded_fails_closed PASSED [ 93%]
tests/test_trajectories_deterministic.py::test_agentevals_trajectory_matcher_modes PASSED [100%]

============================== 15 passed in 1.17s ==============================
```

---

## 3. Points Restants / Prochaine Étape
- Le **Jour 1 (Évaluation de trajectoires d'agents)** est complet et vérifié.
- Prêt à enchaîner sur le **Jour 2 : Suite de Red-Teaming OWASP Agentic 2026** dès votre signal !
