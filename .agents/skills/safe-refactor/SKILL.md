---
name: safe-refactor
description: Procédure standardisée pour auditer un module, écrire ses tests de caractérisation, exécuter une refonte incrémentale et produire un walkthrough vérifié.
---

# Procédure de refonte sécurisée

1. **Cartographier** : Identifier tous les points d'entrée, appelants, effets de bord et dépendances du module cible sans modifier aucun fichier.
2. **Sécuriser** : Exécuter la suite de tests existante. Si la couverture sur les chemins critiques est insuffisante, écrire des tests de caractérisation et confirmer qu'ils passent à 100 %.
3. **Planifier** : Produire un *Implementation Plan* listant fichiers créés, fichiers modifiés, risques de régression et commandes exactes de vérification.
4. **Exécuter par petits lots** : Appliquer une étape atomique à la fois (`Expand -> Migrate -> Contract`), relancer les tests et le linter après chaque lot.
5. **Prouver** : Générer un *Walkthrough* détaillant les commandes exécutées, les résultats réels des tests et les points restants à valider par l'humain.
