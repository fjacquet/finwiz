# FinWiz — plan d’action du 19 décembre 2026

**Objectif utilisateur** — En une minute, savoir où affecter le prochain versement, quelle position revoir et ce qui justifie d’attendre. Une abstention expliquée est un résultat valide.

**Point de départ** — Le rapport du 18 décembre affichait 42 décisions pour 71 analyses et aucune des 70 paires de seuils disponibles. Une ancienne analyse vide classée parmi les actions masquait notamment un ETF récent. Reproduire ces écarts avec les [tests de relecture](tests/unit/reporting/test_decision_report.py) et les [tests du rapport](tests/unit/reporting/test_report_layout.py). Les archives personnelles restent locales.

**Architecture** — Une seule vue typée par exécution alimente les compteurs, les décisions et le HTML. Python calcule les montants et les seuils. Les commentaires IA restent facultatifs et sourcés. Réutiliser les modèles Pydantic, pytest et les composants de rendu existants.

## Trajectoire proposée

| Étape | Lots | Résultat utilisable | Effort indicatif pour une personne |
|---|---|---|---|
| A | 1 à 3 | Une page fiable, régénérable hors ligne | 5 à 8 jours |
| B | 4 et 5 | Simulation du prochain versement et comparaison indicielle | 5 à 10 jours |
| C | 6 et 7 | Zones de prix et évaluation historique | 3 à 6 semaines selon les données |
| Simplification | 8 | Inventaire dès le lot 1, retraits après preuve de parité | 2 à 4 jours pour le premier passage |

Chaque lot donne lieu à une revue indépendante. Commencer les mesures du lot 8 dès la référence initiale. Aucune migration générale avant la page utilisable. Les estimations excluent l’acquisition de données sous licence.

## Avancement du 19 décembre

- [x] Comparer les fichiers entre répertoires et conserver les seuils validés dans la fusion (commit `14e00504`). La relecture locale retrouve 71 notes et 70 paires de seuils sur 73 positions.
- [x] Utiliser les mêmes règles pour les compteurs du résumé et du tableau. Inclure les notes intermédiaires dans la répartition. Distinguer une moyenne absente d’un zéro observé.
- [ ] Garantir l’appartenance à la session. La date de modification reste un indice insuffisant.

## Protocole de reproduction

- [ ] Vérifier les modifications locales. Préserver les fichiers personnels et ne jamais versionner les positions, les journaux ou les exports réels.
- [ ] Avant toute nouvelle exécution, conserver localement une copie datée des artefacts du 18 décembre, y compris les fichiers de cache sélectionnés. Conserver les dates de modification. Ne pas relancer une collecte payante.
- [ ] Exécuter les tests de référence et consigner les échecs préexistants.

```bash
git status --short
uv run --frozen python -m pytest -q tests/unit/orchestrators/test_reporting_orchestrator.py tests/unit/orchestrators/test_portfolio_review.py tests/unit/quantitative/test_tactical_pricing.py tests/unit/scoring/test_risk_scorer.py
```

- [ ] Créer tests/unit/reporting/test_decision_report.py avec un jeu synthétique. Inclure une action, un ETF dont le cache ancien contredit le JSON récent, une crypto analysée sans cours et un titre sans analyse. Donner des seuils aux deux premiers.
- [ ] Écrire les assertions sur le HTML et le résumé issus du même parcours. Attendre 4 lignes, 3 analyses, 2 valorisations si seuls les deux premiers ont un cours, 2 paires de seuils, une seule analyse absente. Vérifier l’échec avant correction.

## Lot 1 — Réconcilier les résultats (P0)

**Points d’entrée** — src/finwiz/orchestrators/reporting/data_loading.py, orchestrators/portfolio_review/merge.py et schemas/portfolio_review.py sous src/finwiz.

- [ ] Produire une table de contrôle locale par instrument avec identifiant, classe, session, fichier retenu, date, note, décision, prix, seuils et motif d’exclusion. Expliquer les 75 résultats chargés pour 73 positions. Vérifier la priorité du cache avant de conclure.
- [ ] Préférer les résultats de la session en mémoire. Pour la relecture, utiliser la liste explicite des fichiers de cette session. Marquer les archives sans provenance comme incertaines. Tester deux sessions et deux places portant le même symbole.
- [ ] Conserver une seule fonction de fusion. Transmettre les seuils, la devise et les statuts sans remplacer une absence par zéro. Dériver les compteurs et les lignes de la même collection.
- [ ] Comparer les 36 sous-performants et les 17 ventes instrument par instrument. Nommer séparément les règles si elles diffèrent. Ne pas compter les alternatives comme des positions couvertes.
- [ ] Séparer l’état financier du statut technique de facturation. Conserver le code de sortie documenté et tester tests/unit/analysis/test_run_gate.py.

**Acceptation** — Chaque ligne du 18 décembre est expliquée. Les 31 lignes en attente et les 70 jeux de seuils sont des constats à examiner, jamais des constantes du programme. Aucune note A ne disparaît sans raison. La synthèse et le détail ont les mêmes dénominateurs ou affichent leurs différences.

## Lot 2 — Sécuriser les chiffres et le vocabulaire (P0)

- [ ] Dans [les tests de RiskScorer](tests/unit/scoring/test_risk_scorer.py), comparer une entrée vide aux observations réelles de volatilité 0,20, drawdown −0,20 et bêta 1,0. Le calculateur historique attribue 0,84 aux deux cas. Distinguer la provenance des valeurs, suspendre toute décision automatique sans risque exploitable et documenter les mesures applicables à chaque classe.
- [ ] Tester les positions sur plusieurs comptes et les imports répétés dans tests/unit/scoring/test_portfolio_valuation.py. Agréger uniquement les lignes identifiées comme distinctes et compatibles. Signaler tout conflit.
- [ ] Dans quantitative/tactical_pricing.py et reporting/sections/holdings.py, afficher séparément cours daté, objectif technique, seuil de protection, prix limite d’achat et zone d’allègement. Conserver la lecture des anciens champs. Laisser indisponibles les deux derniers sans modèle adapté.
- [ ] Remplacer les conseils déduits directement d’une lettre par une règle explicite et testable. Montrer le sous-total valorisé et ses exclusions. Pour une moyenne pondérée, publier le poids couvert et limiter le dénominateur aux positions valorisées et notées.

**Acceptation** — Un actif sans données ne déclenche aucune vente. Un objectif haussier ne devient jamais une limite d’achat. Une protection ne devient jamais une prise de bénéfice. Tester ces trois cas dans le HTML.

## Lot 3 — Livrer la première page (P0)

- [ ] Construire une vue dans src/finwiz/reporting/sections/decision_summary.py et la brancher au générateur actuel. Garder le rapport détaillé accessible en annexe pendant la transition.
- [ ] Afficher date, devise, couverture et anomalies bloquantes. Classer au maximum trois décisions selon leur impact monétaire et la qualité des données. En l’absence de mandat, présenter les points à vérifier et les informations nécessaires.
- [ ] Pour chaque ligne afficher action envisagée, montant ou indisponibilité motivée, raison, risque, alternative et déclencheur de révision. Retirer de la première page les métriques techniques et les arguments marketing.
- [ ] Tester un portefeuille complet, incomplet et sans intervention utile. Régénérer deux fois depuis les mêmes fichiers, réseau et IA désactivés. Comparer les décisions et montants.

**Revue utilisateur** — Ouvrir la page et chronométrer la recherche des trois réponses de l’objectif. Si une réponse exige une annexe, corriger la page avant d’ajouter des fonctions. Aucune suggestion chiffrée personnalisée avant le lot 4.

## Lot 4 — Simuler le prochain versement (P1)

- [ ] Définir avec le propriétaire la devise de consommation, l’horizon, la réserve minimale, le versement, les allocations cibles et bandes, les plafonds de concentration, les restrictions fiscales et les frais du courtier. Aucune hypothèse de résidence d’après la devise.
- [ ] Valider des cibles totalisant 100 %. Traiter la réserve une seule fois. Bloquer la simulation en cas de valorisation incomplète susceptible de modifier les poids. Séparer les simulations des ordres réels.
- [ ] Calculer le déficit par poche après versement. Répartir le budget au prorata des déficits admissibles, appliquer plafonds, frais et arrondis, puis afficher le reliquat. Privilégier le rééquilibrage par apports avant une vente.
- [ ] Tester le cas fictif de 10 000 € investis, 500 € à placer et 6 100 € dans une poche cible de 60 %. Son déficit vaut 200 €. Vérifier aussi un budget nul, des frais supérieurs au versement et deux poches en concurrence.

**Acceptation** — Achats, frais et liquidités restantes égalent le versement disponible. Chaque scénario affiche les poids avant et après et l’option de ne rien faire.

## Lot 5 — Comparer les indices et les idées de placement (P1)

- [ ] Distinguer l’indice de référence du fonds achetable. Choisir selon le mandat un univers mondial incluant les émergents (MSCI ACWI ou FTSE All-World) ou développé (MSCI World). Réserver le S&P 500 à la comparaison américaine.
- [ ] Décomposer les ETF par sous-jacent avec date et taux de couverture. Additionner exposition directe et indirecte. Exemple synthétique, 5 % en direct et 20 % dans un fonds contenant 10 % du titre donnent 7 % d’exposition totale.
- [ ] Pour chaque écart significatif, comparer trois options au maximum, dont renforcer l’existant et attendre. Vérifier ISIN, disponibilité, domicile, réplication, liquidité, frais, écart de suivi et change. Écarter les doublons sans bénéfice démontré.
- [ ] Tester deux fonds suivant le même indice et un fonds sans inventaire. Rendre visible la part inconnue.

**Acceptation** — Toute idée explique le manque couvert, son coût et l’effet sur le risque de concentration. Aucun quota de nouveautés.

## Lot 6 — Déterminer des zones d’intervention (P1)

- [ ] Commencer par quelques actions aux flux interprétables. Choisir une méthode adaptée au secteur et comparer avec les multiples historiques. Documenter source, date, flux, dette nette, dilution, actualisation et croissance terminale.
- [ ] Publier trois scénarios et leur sensibilité. Calculer une limite d’entrée à partir de la valeur prudente et d’une marge validée. Distinguer allègement pour concentration, valorisation excessive et invalidation de la thèse.
- [ ] Comparer au rendement attendu de la référence sur le même horizon après frais. Sans hypothèses défendables, indiquer « non estimable ». Pour ETF et cryptos, garder respectivement les bandes d’allocation et le budget de risque.
- [ ] Tester une valeur prudente fictive de 100 et une marge de 20 % donnant 80. Rejeter une croissance terminale supérieure ou égale au taux d’actualisation dans un modèle perpétuel.

**Acceptation** — Chaque seuil est reproductible, daté et accompagné d’une condition de révision. Aucune promesse de rendement.

## Lot 7 — Mesurer l’utilité (P1)

- [ ] Examiner quantitative/performance.py et performance_benchmarks.py avant tout ajout. Reconstituer opérations, flux externes, frais, dividendes et devises. En l’absence d’historique, démarrer un suivi prospectif daté.
- [ ] Comparer la performance pondérée dans le temps à une référence dividendes réinvestis. Pour le rendement personnel, appliquer les mêmes flux datés au scénario indiciel. Utiliser une référence composite pour un portefeuille mixte.
- [ ] Figer les règles avant validation hors échantillon. Mesurer rendement net, baisse maximale, rotation et coût face à l’inaction et aux versements indiciels. Éviter les données futures et documenter les titres disparus.

**Acceptation** — Les tests synthétiques distinguent versement et gain. Les résultats simulés et réellement observés sont séparés. Une règle sans avantage établi reste expérimentale.

## Lot 8 — Retirer la complexité prouvée (transversal)

- [ ] Dès la première séance, inventorier les entrées CLI, tâches planifiées, imports dynamiques, configurations CrewAI, exports publics, scripts et tests. Classer chaque candidat comme actif, optionnel, doublon ou à confirmer.
- [ ] Mesurer les parcours analyse, cache, relecture et rendu seul. Examiner BacktestingTool et RebalancingHistoryTracker. Une absence de couverture isolée ne justifie aucune suppression.
- [ ] Comparer à données égales les décisions avec et sans IA, le temps, les coûts connus et les erreurs. Réserver l’IA aux commentaires vérifiables qui améliorent une décision.
- [ ] Retirer un doublon par changement réversible, après tests de parité. Déprécier les API publiques utilisées. Documenter ce qui reste et pourquoi.

**Acceptation** — Un seul chemin de fusion, aucun appel IA requis pour le rendu, aucune suppression sans vérification des consommateurs. Mesurer les gains de temps et de coût après chaque retrait.

## Vérification et suivi

```bash
uv run --frozen python -m pytest -q tests/unit/reporting/test_decision_report.py
uv run --frozen python -m pytest -q tests/unit
git diff --check
```

Pour chaque lot, noter date, tests exécutés, écarts non résolus et prochain test à écrire. Les commandes ci-dessus sont prévues pour l’implémentation. Les tests de relecture et de cohérence sont dans tests/unit/reporting/.
