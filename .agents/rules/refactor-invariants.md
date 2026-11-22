---
trigger: glob
globs: "*.ts, *.tsx, *.js, *.py, *.java, *.cs, *.go, *.sql"
description: Invariants stricts de rétrocompatibilité, gestion d'erreurs et migrations sûres lors de la refonte du code source et SQL.
---

# Invariants de refonte du code source et des bases de données

1. **Migrations SQL évolutives** : Interdire tout `DROP COLUMN`, `DROP TABLE` ou renommage destructif en une seule étape. Séparer en migration *Expand*, double écriture/lecture, puis migration *Contract*.
2. **Gestion des exceptions (OWASP A10:2025)** : Chaque bloc critique doit échouer en mode fermé (*fail-closed*), annuler proprement les transactions incomplètes et journaliser l'erreur sans exposer de détails internes à l'utilisateur.
3. **Portée stricte** : Ne pas reformater des fichiers hors périmètre du jalon en cours afin de garder les diffs lisibles lors de la revue `/diff` ou `/artifact`.
