# Contrat d'ingénierie et de gouvernance — EVALIA

## Invariants métier et architecture EVALIA (Non négociables)
1. **Intégrité du moteur de fidélité atomique** : Interdiction formelle de casser ou dégrader le moteur de fidélité atomique existant ainsi que son seuil bloquant fixé à `0.85` (0,85).
2. **Typage strict Pydantic v2** : Toute donnée échangée entre l'agent évalué et les évaluateurs (entrées, sorties, traces, trajectoires, verdicts et scores) doit être strictement typée et validée avec **Pydantic v2** (`BaseModel`, `ConfigDict`, validateurs v2).
3. **Tests et validation locale systématiques** : Chaque nouveau module ou modification doit être livré avec ses tests `pytest` (incluant des tests de caractérisation avant toute refonte d'un module existant) et vérifié localement (suite de tests, linter et build) avant toute validation.

## Principes généraux de refonte et sécurité
- **Jamais de réécriture « Big-Bang »** : Appliquer systématiquement *Strangler Fig*, *Branch by Abstraction* ou *Parallel Change* (`Expand -> Migrate -> Contract`).
- **Intégrité des assertions** : Ne jamais masquer un échec de test en contournant, supprimant ou affaiblissant les assertions existantes (ni le seuil `0.85`) sans validation humaine explicite.
- **Sécurité OWASP Top 10:2025 & Agentic 2026** :
  - Comportement *fail-closed* sur les exceptions (aucune validation par défaut en cas d'erreur d'évaluation) et absence de fuite de traces internes.
  - Ne jamais commiter de secrets, jetons, clés API ou fichiers `.env` réels.
  - Toute dépendance ajoutée dans `pyproject.toml` ou `requirements.txt` doit être explicitement justifiée dans l'*Implementation Plan*.
