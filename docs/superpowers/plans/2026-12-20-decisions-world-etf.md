# Page Décisions : lignes face à un ETF monde, humeur du marché, alternatives visibles

> **Pour les agents :** exécution avec superpowers:subagent-driven-development. Implémenteurs et relecteurs de tâche en **Sonnet**, relecture finale de chaque PR en Opus. Étapes en cases à cocher.

**But :** la page `output/finwiz_decisions.html` doit répondre à trois questions : quelles lignes font moins bien qu'un ETF monde, quelle est l'humeur du marché, par quoi remplacer une ligne faible.

**Architecture :** calculs en fonctions pures dans `quantitative/decisions.py`, modèles dans `schemas/decisions.py`, accès réseau seulement dans `orchestrators/reporting/enrichment.py`, rendu dans `reporting/sections/decision_summary.py`. Aucune IA, aucun coût par run.

**Pas de spec écrite :** ce plan part du constat du run du 20.12.2026 (4 candidats, 3 alternatives invisibles, aucune vue marché, « Performance non calculée »).

## Mes choix, à corriger si besoin

- **Indice :** FTSE All-World (monde avec émergents), comparé dans la devise de cotation de chaque ligne, donc sans conversion de change : USD `VWRA.L`, EUR `VWCE.DE`, CHF `VWRL.SW`, GBP `VWRP.L`. Autre devise : pas de comparaison, cellule « — ».
- **Périodes :** 1, 3 et 5 ans, rendement cumulé dividendes inclus (cours ajustés). Historique trop court pour une période : « — », jamais un chiffre extrapolé.
- **Humeur du marché :** trois signaux sans clé d'API : niveau du VIX, ETF monde au-dessus ou au-dessous de sa moyenne 200 jours, part de titres de presse positifs sur tes lignes (déjà collectée).
- **Hors périmètre :** élargir la découverte (65 actions scannées, aucun candidat au-dessus de C+). Le score de découverte n'est pas le score composite des lignes ; il faut d'abord un design. Également hors périmètre : la comparaison du portefeuille réel à flux identiques (demande l'historique des opérations).

## Contraintes globales

- `uv run` partout ; commits avec `uv run git commit` ; jamais `data/` ni `output/`.
- pytest-mock seulement ; aucun test unitaire ne touche le réseau.
- Modèles Pydantic dans `schemas/` ; texte de la page en français ; lignes de 180 caractères.
- Chaque PR : tests de régression, doc, ligne CHANGELOG. Merge avec `gh pr merge --merge`, CI verte, avant la PR suivante.

## Points de relecture

- Ligne cotée depuis moins d'un an : toutes les cellules « — », pas d'erreur.
- Téléchargement de l'indice en échec : le bloc dit « Comparaison indisponible », la page se génère quand même.
- Ligne en attente (`grade == "N/A"`) ou sans devise connue : absente du décompte « font moins bien ».
- Cours en pence (`GBp`) : traité comme GBP.
- VIX indisponible : le signal est omis, les deux autres restent.

---

## PR 1 : chaque ligne face à l'ETF monde

### Task 1 : calcul pur

**Fichiers :** `src/finwiz/schemas/decisions.py`, `src/finwiz/quantitative/decisions.py`, `tests/unit/quantitative/test_benchmark_gap.py` (nouveau).

**Produit :**

- `BenchmarkGap(ticker: str, benchmark: str, gaps: dict[int, float | None])`, clés 1, 3, 5 (années), valeur = rendement de la ligne moins rendement de l'indice.
- `cumulative_return(daily: list[float], years: int) -> float | None` : produit des `1 + r` sur les `252 * years` derniers jours ; `None` si moins de `0.9 * 252 * years` valeurs.
- `benchmark_gap(ticker: str, benchmark: str, line: list[float], index: list[float]) -> BenchmarkGap`.

- [ ] Tests d'abord : `test_cumulative_return_one_year` (252 rendements de 0,001 donnent `1.001**252 - 1`), `test_short_history_is_none` (200 valeurs, 1 an : `None`), `test_gap_is_line_minus_index` (ligne +10 %, indice +4 % : écart 0,06 à 1e-9), `test_gap_none_when_either_side_short`.
- [ ] Les voir échouer, implémenter, les voir passer, commit.

### Task 2 : collecte

**Fichiers :** `src/finwiz/orchestrators/reporting/enrichment.py`, `tests/unit/orchestrators/test_benchmark_collection.py` (nouveau).

**Consomme :** `benchmark_gap` ; `finwiz.discovery.market_data.get_returns(tickers, asset_class, period="5y")` ; la devise dans `h.price_targets.currency`.

**Produit :** `WORLD_ETF_BY_CURRENCY = {"USD": "VWRA.L", "EUR": "VWCE.DE", "CHF": "VWRL.SW", "GBP": "VWRP.L"}` et `collect_benchmark_gaps(review: PortfolioReview) -> list[BenchmarkGap]`. Un appel `get_returns` par classe d'actifs, un pour les indices. Vérifier d'abord que `get_returns` renvoie des cours ajustés ; sinon le signaler avant de continuer.

- [ ] Tests avec `mocker.patch` sur `get_returns` : `test_line_compared_in_its_own_currency` (ligne CHF face à `VWRL.SW`), `test_gbp_pence_uses_gbp_listing`, `test_unknown_currency_skipped`, `test_pending_holding_skipped`, `test_index_download_failure_returns_empty_list`.
- [ ] Échec, implémentation, succès, commit.

### Task 3 : rendu

**Fichiers :** `schemas/decisions.py` (`DecisionInputs.benchmark_gaps: list[BenchmarkGap] = []`), `reporting/sections/decision_summary.py`, `reporting/python_report_generator.py:158` (passer `DecisionInputs`), `tests/unit/reporting/test_decision_benchmark_block.py` (nouveau).

Nouveau bloc « Vos lignes face à un ETF monde », placé avant « Prix et performance » :

- phrase de tête : « N lignes sur M font moins bien que l'indice sur 3 ans. » ;
- tableau Titre, Note, Indice, Écart 1 an, 3 ans, 5 ans, trié du plus mauvais écart 3 ans au meilleur, écarts en points avec signe ;
- liste vide : « Comparaison indisponible. » ;
- mention fixe : « Une performance passée ne prédit pas la suivante. Un écart négatif déclenche une revue, pas un ordre. »

- [ ] Tests : `test_block_counts_lines_behind_index`, `test_rows_sorted_worst_first`, `test_missing_period_renders_dash`, `test_empty_gaps_says_unavailable`.
- [ ] Échec, implémentation, succès. Doc : `docs/tutorials/portfolio_analysis.md` (lire le bloc), CHANGELOG. `make test` puis les cibles de `make check`. Commit, PR, CI, merge.

---

## PR 2 : humeur du marché

### Task 4 : calcul, collecte et rendu

**Fichiers :** `schemas/decisions.py`, `quantitative/decisions.py`, `orchestrators/reporting/enrichment.py`, `reporting/sections/decision_summary.py`, `tests/unit/quantitative/test_market_mood.py`, `tests/unit/reporting/test_decision_mood_block.py` (nouveaux).

**Produit :**

- `MarketMood(vix: float | None, vix_label: str | None, above_200d: bool | None, index_return_3m: float | None, bullish_share: float | None)`.
- `market_mood(vix, index_daily: list[float], bullish: int, bearish: int) -> MarketMood`. Libellés VIX : moins de 15 « calme », 15 à 25 « normal », 25 à 35 « tendu », 35 et plus « stress ». `above_200d` : niveau reconstruit des rendements face à sa moyenne sur 200 jours, `None` sous 200 valeurs. `bullish_share = bullish / (bullish + bearish)`, `None` si la somme vaut 0.
- `collect_market_mood(review, holdings_sentiment) -> MarketMood | None` : avant d'écrire un appel, chercher un accès VIX existant (`grep -rn "VIX" src/finwiz/data src/finwiz/orchestrators/extraction`) et le réutiliser ; l'indice vient de `get_returns(["VWRA.L"], "etf", period="1y")`.
- `DecisionInputs.market: MarketMood | None = None` et un bloc « Humeur du marché » en tête de page, trois lignes au plus, chacune omise si sa valeur est `None`.

- [ ] Tests : `test_vix_labels_at_boundaries` (14,9 ; 15 ; 25 ; 35), `test_above_200d_none_under_200_points`, `test_bullish_share_none_without_articles`, `test_block_omits_missing_signals`, `test_block_absent_when_mood_is_none`.
- [ ] Échec, implémentation, succès. Doc, CHANGELOG, contrôles. Commit, PR, CI, merge.

---

## PR 3 : alternatives visibles

### Task 5 : rendu des remplacements

**Fichiers :** `reporting/sections/decision_summary.py`, `tests/unit/reporting/test_decision_alternatives_block.py` (nouveau). Lire `Alternative` dans `schemas/portfolio_review.py:40-65` pour les noms de champs.

Dans « À revoir en priorité », sous chaque ligne D ou F qui a des `alternatives` : « Piste de remplacement : TICKER (score x,xx contre y,yy) ». Sous la liste : « N lignes faibles sans piste de remplacement : … ». La liste couvre toutes les lignes D ou F, pas seulement les 3 premières.

- [ ] Tests : `test_alternative_shown_under_weak_holding`, `test_weak_holdings_without_alternative_are_named`, `test_hold_grade_holding_shows_no_alternative`.
- [ ] Échec, implémentation, succès. Doc, CHANGELOG, contrôles. Commit, PR, CI, merge.

### Task 6 : vérification réelle (soumise à ton accord)

- [ ] Un `uv run kickoff` payant (environ 0,20 $), puis lecture de la page : les trois blocs présents, le décompte du bloc indice cohérent avec le tableau, verdict du run gate.
