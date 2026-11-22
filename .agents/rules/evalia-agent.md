---
trigger: glob
globs: "*.py, *.yaml, *.yml, Dockerfile*"
description: Règles de sécurité, d'isolation Docker Inspect AI et d'hygiène des données pour les fichiers Python, YAML et Docker du projet EVALIA.
---

# Invariants de sécurité et d'isolation — EVALIA

1. **Zéro secret en dur** :
   - Jamais de clés API, tokens d'authentification ou identifiants en dur dans le code source (`.py`), les configurations (`.yaml`, `.yml`) ou les `Dockerfile*`.
   - Charger exclusivement les secrets via des variables d'environnement validées au démarrage (ou gestionnaire de secrets) sans valeur par défaut sensible.

2. **Isolation réseau stricte des conteneurs Inspect AI** :
   - Aucun réseau sortant n'est autorisé dans les conteneurs Docker d'évaluation **Inspect AI** (`network_mode: none` ou désactivation explicite de l'accès réseau externe pendant l'exécution des sandboxes d'évaluation).
   - Les environnements d'exécution des agents évalués doivent être totalement hermétiques pour éviter toute exfiltration de données ou dépendance externe non maîtrisée.

3. **Séparation stricte données de test synthétiques / code de production** :
   - Les jeux de données synthétiques, payloads de red-teaming (OWASP Agentic 2026), fixtures et trajectoires simulées doivent résider exclusivement dans les répertoires dédiés aux tests/évaluations (`tests/`, `evals/`, `datasets/`).
   - Aucun couplage, import inverse ou donnée de test synthétique ne doit polluer les modules du code de production.

4. **Typage et rétrocompatibilité** :
   - Utiliser exclusivement **Pydantic v2** pour les schémas d'échange entre l'agent évalué et les évaluateurs.
   - Préserver le contrat et le seuil bloquant (`0.85`) du moteur de fidélité atomique dans les pipelines CI/CD (`.yaml` / `.yml`).
   - Ne pas reformater les fichiers hors périmètre du jalon en cours afin de garder des diffs propres et lisibles.
