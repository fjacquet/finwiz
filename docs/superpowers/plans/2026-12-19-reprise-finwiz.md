# FinWiz — Plan de reprise du samedi 19 décembre 2026

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Objectif** — Empêcher qu'une absence de données soit interprétée comme un risque faible et rendre la valorisation vérifiable.

**Architecture** — Conserver les calculateurs Python. Faire circuler la disponibilité des mesures depuis la collecte jusqu'au rapport. Traiter la consolidation dans un changement indépendant.

**Technologies** — Python 3.13, pytest, pytest-mock, Pydantic, Jinja, uv.

**Référence** — Revue du 18 décembre, révision locale 19107a16. Les règles proposées ci-dessous restent à valider sur les parcours réels.

## Contraintes communes

- Travailler hors ligne sur des données synthétiques, sans appels payants.
- Préserver les modifications locales, notamment CLAUDE.md, src/finwiz/analysis/CLAUDE.md, uv.lock et les fichiers non suivis. Ajouter les changements sélectivement avec git add -p.
- Garder les seuils et pondérations actuels pour les entrées complètes. Séparer toute révision du modèle financier.
- Pour chaque lot, conserver la sortie du test qui reproduit le défaut, puis celle du même test après correction. Un commit par lot validé.

## Demain matin — établir la référence (30 à 45 min)

- [ ] Comparer HEAD et l'état local à la référence. Lire le plan du 21 novembre sur les échelles de risque et vérifier ce qui est déjà intégré.
- [ ] Exécuter depuis la racine et noter les échecs préexistants.

```bash
git status --short
git rev-parse --short HEAD
.venv/bin/python -c 'from finwiz.scoring.risk_scorer import RiskScorer; print(RiskScorer().calculate_risk_score({}))'
.venv/bin/python -m pytest -q tests/unit/scoring/{test_risk_scorer,test_deep_analysis_scorer,test_portfolio_valuation}.py
```

- [ ] Confirmer le résultat historique de 0,84 sur une entrée vide. Il est établi au niveau du calculateur. La publication effective dans un rapport reste à vérifier.
- [ ] Suivre les valeurs depuis la collecte. Relever les substitutions effectuées avant RiskScorer et les éventuelles protections après calcul.

```bash
rg -n 'calculate_risk_score|risk_score|record_defaulted_field' src/finwiz/{scoring,schemas,reporting,templates}
rg -n 'max_drawdown|volatility|beta' src/finwiz/{data,tools,orchestrators}
```

## Demain matin — lot 1, provenance (1 à 2 h)

Fichiers principaux — src/finwiz/scoring/risk_scorer.py et tests/unit/scoring/test_risk_scorer.py.

- [ ] Ajouter ce test au module existant en réutilisant la fixture scorer ou en le plaçant dans la classe qui la définit.

```python
def test_observed_beta_at_default_is_calculated(scorer, mocker):
    metrics = mocker.Mock()
    scorer.set_data_quality_metrics(metrics)
    scorer._safe_get_float({"beta": 1.0}, "beta", 1.0)
    metrics.record_calculated_field.assert_called_once_with("beta")
    metrics.record_defaulted_field.assert_not_called()
```

- [ ] Lancer le test avec la commande ci-dessous. Vérifier que l'échec porte sur la catégorie enregistrée.

```bash
.venv/bin/python -m pytest -q tests/unit/scoring/test_risk_scorer.py -k observed_beta
```

- [ ] Étendre aux observations 0.20 et -0.20, puis aux champs absents, nuls, non numériques, NaN et infinis. Exiger un seul événement par champ.
- [ ] Dans `_safe_get_float`, vérifier `math.isfinite` après conversion. Dans `_track_calculated_field`, utiliser uniquement le marqueur None pour une substitution. Supprimer la comparaison avec la valeur par défaut.
- [ ] Relancer le module complet. Vérifier que les trois observations réelles donnent encore 0,84 et trois événements de calcul.
- [ ] Examiner git diff puis isoler le commit « Corriger la provenance des mesures de risque ».

## Demain après-midi — lot 2, risque indisponible (2 à 4 h pour la première tranche)

**Décision proposée** — Commencer par le cas sans aucune mesure exploitable. Pour les données partielles, afficher les champs absents et suspendre la recommandation automatique jusqu'à validation d'une règle par classe d'actifs. Distinguer une mesure inapplicable d'une mesure attendue mais manquante, notamment pour le bêta.

| Entrées | Résultat attendu |
|---|---|
| Aucune ou toutes invalides | Risque indisponible, aucune note composite ni recommandation automatique |
| Une ou deux mesures | Couverture explicite, aucune recommandation automatique |
| Trois mesures observées | Score et note identiques à la référence |
| Trois valeurs injectées en amont | Même traitement que trois mesures absentes |

- [ ] Dans tests/unit/scoring/test_deep_analysis_scorer.py, partir d'une fixture complète. Retirer uniquement les trois mesures de risque et conserver les autres données. Vérifier si le flux bloque déjà la publication.
- [ ] Ajouter les quatre cas du tableau dans les tests du calculateur et du parcours complet. Tester aussi une série historique permettant de recalculer une mesure réelle.
- [ ] Dans risk_scorer.py, exposer les champs observés et manquants dans les détails, même sans collecteur de métriques. Préserver la provenance des substitutions en amont. Prévoir un score optionnel pour le cas vide.
- [ ] Dans deep_analysis_scorer.py, traiter l'indisponibilité avant _compute_weighted_score. Réutiliser le mécanisme d'analyse incomplète existant si disponible. Vérifier les chemins de repli et le recalcul stratégique.
- [ ] Dans score_result_builder.py et les schémas concernés, empêcher la fabrication d'une note, d'un conseil ou d'une justification chiffrée lorsque le score manque. Tester la sérialisation puis la relecture JSON.
- [ ] Dans reporting/deep_analysis_report_generator.py et reporting/enriched_analysis_report_generator.py, supprimer les substitutions numériques pour ce cas. Adapter templates/crew_reports/deep_analysis_report.html.j2 et templates/enriched_analysis_report.html.
- [ ] Tester le HTML rendu dans les deux formats. La section risque doit afficher « Données insuffisantes » sans pourcentage ni mention « Faible ». Vérifier séparément le vrai score zéro.
- [ ] Vérifier qu'un actif incomplet ne bloque pas les autres positions, que la couverture le signale et que les anciens résultats en cache sans provenance ne deviennent pas des observations fiables.

```bash
.venv/bin/python -m pytest -q tests/unit -k 'risk_scorer or deep_analysis or enriched_analysis or run_gate'
```

- [ ] Livrer ensemble le contrat et ses consommateurs une fois les tests verts. Si le lot dépasse la journée, conserver le dernier état stable et noter le premier test restant à faire passer.

## Fin de journée (20 min)

- [ ] Relancer les trois modules du matin et comparer les résultats à la référence.
- [ ] Exécuter git diff --check et git status --short. Consigner dans ce document les commits, commandes, écarts et prochaine action.
- [ ] Objectif minimal de la journée — lot 1 validé et reproduction documentée du cas vide jusqu'au dernier consommateur accessible hors ligne.

## Jours suivants — lot 3, valorisation (1 à 2 jours)

- [ ] Suivre les positions jusqu'à src/finwiz/orchestrators/portfolio_review_orchestrator.py puis scoring/portfolio_valuation.py. Chercher une déduplication préalable et identifier les clés de compte, instrument, place et devise disponibles.
- [ ] Examiner test_duplicate_ticker_collapses_last_wins dans tests/unit/scoring/test_portfolio_valuation.py. Le comportement actuel est intentionnel. Distinguer deux positions légitimes d'un import répété avant de changer le contrat.
- [ ] Écrire un test avec 100 et 50 titres du même instrument dans deux comptes à 10 EUR, puis un second instrument à 500 EUR. Attendre 2 000 EUR et des poids de 75 % et 25 %.
- [ ] Tester séparément import répété, homonymes sur deux places, quantité inconnue, prix absent et change absent. En cas d'identité ambiguë, signaler le conflit sans addition silencieuse.
- [ ] Consolider les lignes identifiées avant de construire le dictionnaire. Adapter schemas/portfolio_valuation.py si la clé ticker ne suffit plus. Vérifier que les rapports distinguent le sous-total valorisé du patrimoine total.
- [ ] Relancer les tests et isoler le commit de valorisation.

```bash
.venv/bin/python -m pytest -q tests/unit -k 'portfolio_valuation or portfolio_review'
```

## Suite du chantier

1. **Échelles et invariants, 2 à 3 jours.** Cartographier chaque conversion entre sécurité sur 1 et risque sur 5. Tester les bornes, la monotonie et les seuils dans les rapports et le classement des alternatives.
2. **Validation financière, 2 à 4 semaines.** Figer le modèle actuel comme référence. Utiliser des données disponibles à chaque date, inclure les titres disparus, séparer calibration et évaluation chronologique. Comparer par classe d'actifs rendement net, baisse maximale et rotation à un indice adapté. Tester séparément la règle du bêta et la pondération 40/30/30.
3. **Architecture, après stabilisation.** Tracer les dépendances entre flows, orchestrators et scoring. Extraire en premier un parcours quantitatif exécutable hors ligne sans CrewAI. Vérifier la parité sur les données complètes avant tout déplacement supplémentaire.

Les durées sont indicatives. La disponibilité de données historiques datées conditionne le backtest.
