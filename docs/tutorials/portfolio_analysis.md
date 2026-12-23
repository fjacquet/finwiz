---
title: "Portfolio Analysis Tutorial"
description: "Learn how to analyze your portfolio holdings and interpret the comprehensive analysis results"
category: "tutorials"
tags:
  - "portfolio"
  - "analysis"
  - "holdings"
  - "tutorial"
date: "2025-10-26"
source: "tutorials/portfolio_holdings_analysis_user_guide.md"
---

# Portfolio Analysis Tutorial

Learn how to analyze your portfolio holdings and interpret the comprehensive analysis results, price targets, alternatives, and A+ improvement recommendations.

## Overview

The Portfolio Holdings Analysis feature provides comprehensive, actionable analysis for each holding in your portfolio. This tutorial explains how to interpret the analysis results and take action on the recommendations.

## Prerequisites

Before starting, ensure you have:

- FinWiz installed and configured (see [Getting Started](getting_started.md))
- Portfolio data in CSV format
- Required API keys configured

## Setting Up Your Portfolio Data

### Portfolio CSV Files

Your portfolio holdings should be stored in CSV files:

- **ETFs**: `data/etf.csv`
- **Stocks**: `data/stock.csv`
- **Crypto**: `data/crypto.csv` (if applicable)

### CSV Format

Use this format for your portfolio files:

```csv
Name,Ticker,Currency
Apple Inc,AAPL,USD
Microsoft Corporation,MSFT,USD
Vanguard Total Stock Market ETF,VTI,USD
Bitcoin,BTC,USD
```

**Important Notes**:

- Use official ticker symbols
- Specify the correct currency
- Include the company/fund name for clarity

## Running Portfolio Analysis

Use the project entry point to preserve the run gate exit status. The full
flow includes external services and can incur charges. For an existing
snapshot, use the offline replay command below.

```bash
uv run kickoff
```

Deep analysis runs for every active holding. There is no asset-class switch.

## Understanding Your Portfolio Report

### Portfolio Dashboard

The top section shows your portfolio overview:

- **📊 Total Holdings**: Number of assets in your portfolio
- **🎯 Grade Distribution**: Breakdown across all eight grades (A+, A, B+, B, C+, C, D, F)
- **💎 A+ Opportunities**: Number of A+ rated alternatives available

There is no "Portfolio Health Score" tile in the report — the report
generator emits no such field. A 0-100 health score does not exist anywhere
in the codebase; the only "health score" concept belonged to the
rebalancing/monitoring subsystem, deleted along with the rest of the orphan
quantitative rebalancing island — it was never wired into the flow (#195).

### Grade System

The scoring engine produces eight grades, not six:

| Grade | Meaning | Action |
|-------|---------|--------|
| **A+** 🌟 | Exceptional quality | Keep, consider adding more |
| **A** ✅ | High quality | Keep |
| **B+** 👍 | Good quality | Keep, monitor |
| **B** 👍 | Good quality | Keep, monitor |
| **C+** ⚠️ | Average quality | Keep, monitor |
| **C** ⚠️ | Average quality | Keep, do not add |
| **D** 🔻 | Below average | Review for replacement |
| **F** ❌ | Poor quality | Recheck thesis and exit costs |

#### How to read a grade

The letter is a **rank within the asset class** of this run, not a score cut.
In an asset class with 10 or more graded holdings, the best 5 % get A+, the next
10 % A, then B+ 15 %, B 20 %, C+ 20 %, C 15 %, D 10 % and F the last 5 %. A
smaller class (crypto today) keeps the absolute scale (A+ ≥ 0.95 … F < 0.50).
Each per-holding page says which basis applies: "rang dans la classe d'actifs"
or "échelle absolue". The composite score itself stays absolute.

- **SELL** needs the bottom 10 % of the class **and** either an absolute score
  below 0.50 or an AI analysis that concludes "vendre". The page shows the
  criterion ("Raison : …"). In a small class, SELL means a score below 0.50.
- **BUY** needs the top 15 % of the class and a score of at least 0.75 (0.85 in
  a small class).
- D and F are the review set: they look for alternatives and count as
  underperformers.

### Individual Holding Analysis

Each holding includes:

- **Current Grade**: Letter grade (A+ to F)
- **Composite Score**: Numerical score (0.0-1.0)
- **Risk Assessment**: The risk component ranges from 0 to 1, with higher values indicating lower risk
- **Price Targets**: Tactical upside scenario and downside alert when available
- **Alternative Suggestions**: Better investment options

## Interpreting Price Targets

The tactical objective is an upside scenario. The protection level signals
a need to review downside risk. The separate decision brief can estimate
a fundamental entry zone when supplied with dated cash-flow assumptions.

### Lire la synthèse et simuler un versement

Le rapport familial propose un lien vers `output/finwiz_decisions.html`.
La synthèse est produite en Python à partir des résultats de l’exécution.
Les notes servent à classer les dossiers à revoir. Un signal de vente issu
de la note ne démontre ni une perte historique ni une surévaluation.

### Trier et copier le tableau des positions

Le tableau des positions est ouvert par défaut. Les lignes détenues (avec une
quantité dans le CSV) sont en gras ; les autres sont des valeurs suivies.
`Δ Objectif` et `Δ Protection` donnent l’écart entre le seuil et le cours, en
pourcentage du cours : `+4,37 %` place l’objectif 4,37 % au-dessus, `−0,83 %`
place la protection 0,83 % en dessous. La protection est un seuil de revue, placé
hors du bruit quotidien : la franchir invite à relire le dossier, pas à vendre. La date des cours figure dans la
phrase d’introduction.
Chaque titre noté renvoie à sa page détaillée
(`output/<classe>/<TICKER>_report.html`) ; une ligne en attente n’a pas de lien.
La flèche ↗ à côté de chaque titre ouvre sa cotation sur Yahoo Finance dans un
nouvel onglet ; elle n’entre ni dans le tri ni dans la copie.

Un clic sur un en-tête trie chaque tableau de la page, un second clic inverse
l’ordre ; les lignes sans valeur (« — ») restent en bas. Le bouton « Copier le
tableau » copie l’en-tête et les lignes visibles, séparés par des tabulations,
avec un signe moins ASCII : le collage dans un tableur donne une colonne par champ.

### Lire le bloc « Vos lignes face à un ETF monde »

Ce bloc compare chaque ligne détenue et notée (une valeur simplement suivie,
sans quantité, n’est pas comparée) à un ETF monde coté dans sa devise
(VWRA.L, VWCE.DE, VWRL.SW ou VWRP.L). Les écarts sont des points de rendement
cumulé sur 1, 3 et 5 ans : `+6,0` signifie six points de plus que l’indice,
`−3,2` trois points et deux dixièmes de moins. Le tableau commence par le pire
écart à 3 ans. Une ligne plus jeune qu’une période est comparée sur la même durée plus
courte, indice compris, si elle couvre au moins 90 % de la période ; sinon un
tiret s’affiche. Les fenêtres de 1 et 3 ans sont comptées en jours de bourse :
deux places peuvent différer de quelques jours. La phrase de tête
compte les lignes en retard sur 3 ans parmi celles qui ont une mesure. Un écart
négatif déclenche une revue, pas un ordre. Sans données de marché, le bloc
indique « Comparaison indisponible. ». La relecture locale
(`scripts/replay_decisions.py`) ne télécharge aucun cours et affiche donc
toujours « Comparaison indisponible. ».

### Lire le bloc « Humeur du marché »

Ce bloc, en tête de la page de décision, donne au plus trois indicateurs de
contexte : le VIX avec son libellé (moins de 15 calme, 15 à 25 normal, 25 à 35
tendu, 35 et plus stress), la position de l’indice monde (VWRA.L) par rapport à
sa moyenne sur 200 jours avec son rendement sur 3 mois, et la part de titres de
presse positifs parmi les titres tranchés (les titres neutres sont exclus), sur
vos valeurs, y compris celles simplement suivies. Une ligne dont la donnée manque est omise ; sans
aucune donnée, le bloc disparaît. Ce sont des indicateurs de contexte, pas un
signal d’achat ou de vente. La relecture locale n’affiche pas ce bloc.

### Lire le bloc « À revoir en priorité »

Ce bloc liste toutes les lignes notées D ou F, valorisées et à confiance élevée
(plus de limite à trois). Sous chaque ligne, la meilleure piste de remplacement
connue s’affiche avec son score de découverte, qui n’est pas comparable à la
note de la ligne ; les lignes faibles sans piste sont nommées sous la liste, de
même que les lignes faibles à confiance faible, nommées mais non listées. Une piste est un point de départ pour une
revue, pas un ordre d’arbitrage. Les lignes en attente d’analyse n’y figurent pas.

### Relecture locale

Depuis la racine du projet, après une analyse complète, lancer la commande suivante.

```bash
uv run --frozen python scripts/replay_decisions.py
```

Ouvrir `output/finwiz_decisions_replay.html`. Cette commande écrit uniquement
la page de relecture. Elle ne demande aucun cours ni commentaire IA.
L’option `--root` accepte un autre répertoire d’archives. Conserver ensemble
`run_summary.json`, le journal JSONL sous `run_ledger/`, le fichier
`portfolio/portfolio_review.json` et les JSON par classe de titres.
Le résumé technique peut échouer à cause d’un coût IA inconnu même quand
la valorisation est disponible. La synthèse sépare couverture, prix et notes.

Un résultat sans événement de fin réussi, hors session ou de classe
différente reste en attente. Pour les anciens fichiers sans identifiant,
la date UTC est rapprochée de la fenêtre du journal. Cette correspondance
ne garantit pas la provenance de chaque mesure. La relecture conserve
les scores historiques. Une nouvelle analyse est nécessaire pour bénéficier
du nouveau calcul du risque.

### Données personnelles facultatives

Placer les hypothèses dans un fichier JSON local hors Git. Chaque section
est facultative. Supprimer les exemples avant toute utilisation personnelle.

```bash
uv run --frozen python scripts/replay_decisions.py --inputs output/decisions-privees.json
```

Les valeurs suivantes sont entièrement fictives. Remplacer AAA et BBB
par les identifiants du portefeuille et associer chaque ligne à une poche.

```json
{
  "mandate": {
    "contribution_eur": 500,
    "reserve_eur": 0,
    "fee_eur": 0,
    "targets": {"Monde": 0.6, "Autres": 0.4},
    "sleeves": {"AAA": "Monde", "BBB": "Autres"},
    "bands": {"Monde": 0.01},
    "consumption_currency": "EUR",
    "horizon_years": 10,
    "tax_constraints": "Exemple fictif",
    "max_exposure": 0.7,
    "benchmark": "Indice fictif"
  },
  "funds": {
    "BBB": {"as_of": "2026-01-01", "source": "Exemple", "weights": {"AAA": 0.1, "CCC": 0.9}}
  },
  "options": [
    {"isin": "XX0000000000", "benchmark": "Indice fictif", "source": "Exemple",
     "as_of": "2026-01-01", "domicile": "Exemple", "currency": "EUR", "replication": "physique",
     "fee_rate": 0.002, "tracking_difference": -0.0025, "spread": 0.001, "available": true}
  ],
  "valuations": [
    {"ticker": "AAA", "currency": "EUR", "price": 95, "next_fcff": 10,
     "net_debt": 0, "diluted_shares": 1, "discount_rate": 0.1,
     "terminal_growth": [0, 0.01, 0.02], "margin": 0.2,
     "as_of": "2026-01-01", "source": "Exemple", "review_if": "le flux annuel baisse"}
  ],
  "history": {
    "kind": "simulated", "currency": "EUR", "source": "Exemple", "benchmark": "Indice fictif",
    "points": [
      {"date": "2026-01-01", "value": 100, "index_level": 100},
      {"date": "2026-02-01", "value": 160, "flow": 50, "index_level": 105}
    ]
  }
}
```

### Interprétation des calculs

- **Allocation.** Les cibles totalisent 1. La réserve provient du versement.
  Le déficit de chaque poche est calculé après apport hors réserve. Les
  bandes sont des écarts absolus de poids. Le budget après frais fixes
  est réparti proportionnellement entre les déficits admissibles.
  Les centimes non distribués restent en liquidités. Avec 6 100 et 3 900 €
  et les cibles de l’exemple, les apports sont de 200 et 300 €.
  La simulation reste au niveau des poches. Fiscalité, fractions de parts,
  conversion de devises et faisabilité des ordres doivent être contrôlées.
- **Expositions.** Les fonds sont décomposés sur un niveau. Les parts
  inconnues restent visibles. Comparer des identifiants homogènes et des
  inventaires à la date de la simulation. Un plafond s’applique aux
  expositions connues et à la part inconnue par prudence.
- **Supports.** Parmi les options déclarées disponibles pour le même indice,
  le plus faible écart de suivi absolu passe en premier, puis la fourchette
  et les frais. Fournir des chiffres datés et comparables. Confirmer ISIN,
  domicile, liquidité et disponibilité auprès du courtier. Aucune recherche
  automatique dans un catalogue externe.
- **Valorisation.** Pour une société mature à flux stables, valeur par action
  égale au flux libre futur pour l’entreprise divisé par le coût du capital
  moins la croissance perpétuelle, puis diminué de la dette nette et divisé
  par les actions diluées. Employer des unités cohérentes. L’exemple donne
  100, 111,11 et 125 € et une limite d’étude de 80 €. Les champs facultatifs
  `comparable_value`, `trading_cost_rate` et `benchmark_return_net` permettent
  une comparaison indicative. Éviter cette formule pour les fonds, les
  banques, les cryptos et les activités à flux instables.
- **Historique.** Utiliser `observed` pour les données réelles, `simulated`
  pour un scénario. Fournir une mesure à chaque flux et un indice de
  rendement total dans la même devise. Les flux externes sont positifs pour
  un apport, négatifs pour un retrait, en fin de période. Les valeurs
  incluent distributions et frais. `fees` et `traded` sont les frais déjà
  déduits et le montant brut échangé par période. Le premier point représente
  le capital initial. L’exemple donne 10 % contre 5 %, soit 160 contre 155 €.
  La baisse maximale dépend de la fréquence des points. La rotation brute
  est le montant échangé rapporté à la moyenne des valorisations observées.

### Contrôle avant utilisation

Les CSV donnent le symbole, la devise et la provenance de ligne. Un import
répété de la même ligne est ignoré. Des positions compatibles provenant
de fichiers distincts sont additionnées. Un conflit dans le même fichier ou
une différence de classe ou de devise exige de clarifier la source.
Une quantité inconnue rend la position non valorisable.
Une ligne sans `Quantity` est une valeur surveillée : elle est analysée et
notée, mais reste hors allocation et hors contrôle de valorisation du run.
Ne pas saisir de quantité fictive pour la faire compter comme position.
Écrire les quantités sans séparateur de milliers et avec un point : `1000` ou
`1.5`. Une valeur comme `1'000` ou `1,5` arrête le run et chaque ligne en cause
est citée. Un fichier absent ou illisible l’arrête aussi. Sans crypto, garder
un `crypto.csv` réduit à sa ligne d’en-tête.
Pour un fichier à cinq colonnes, la variante à six champs
`Example,AAA,Yahoo:AAA,USD,true,5` est reconnue uniquement quand le symbole
supplémentaire répète le titre. Vérifier les colonnes à la source en cas de doute.

Le risque exige une volatilité exploitable et le contrôle amont impose
un bêta observé aux actions. Le calcul répartit les poids entre les mesures
disponibles. L’objectif technique et le seuil de protection sont séparés des
scénarios fondamentaux. En cas de devises divergentes, vérifier la cotation
et les unités avant de comparer les valeurs.

Pour évaluer une stratégie, figer les règles et le mandat à la date initiale,
archiver les hypothèses et les titres sortis, puis comparer hors échantillon
les décisions, le maintien et les apports indiciels aux mêmes dates. Sans
historique vérifié, conserver les résultats comme simulations. Ne jamais
versionner les positions, les extraits de compte ou les rapports personnels.

## Evaluating Alternative Investments

### When Alternatives Are Suggested

Alternatives appear for holdings in the review set, **D and F**
(`REVIEW_GRADES`). `AlternativeFinder` returns nothing for C and above. A
candidate must beat the holding's **composite score**: the holding's letter is
a rank in your portfolio, a candidate's letter is absolute, so letters are not
compared. The system identifies better investment options by:

1. **Prioritizing A+ Candidates**: First checks for A+ rated alternatives
2. **Matching Asset Class**: Ensures alternatives are in the same asset class
3. **Comparing Metrics**: Evaluates expense ratios, fundamentals, and liquidity
4. **Calculating Improvements**: Shows expected grade and score improvements

### Comparison Analysis

Each alternative shows a detailed comparison:

| Metric | Current Holding | Alternative | Improvement |
|--------|----------------|-------------|-------------|
| **Grade** | C | A+ | ⬆️ +2 grades |
| **Expense Ratio** | 0.45% | 0.15% | ⬇️ -0.30% |
| **5Y Return** | 8.2% | 12.5% | ⬆️ +4.3% |
| **Risk Score** | 6/10 | 5/10 | ⬇️ Lower risk |

### Key Advantages

Each alternative lists specific advantages:

- ✅ **Lower costs**: Save $300/year on $100k investment
- ✅ **Better diversification**: 500 holdings vs 50
- ✅ **Higher liquidity**: $2B daily volume vs $50M
- ✅ **Stronger fundamentals**: Better P/E, growth metrics

### Transition Strategies

**Immediate Swap** 🚀

- Best for: Tax-advantaged accounts (IRA, 401k)
- Action: Sell current, buy alternative same day
- Tax Impact: None (tax-deferred account)

**Gradual Transition** 📅

- Best for: Taxable accounts with gains
- Action: Sell 25% per quarter over 1 year
- Tax Impact: Spread capital gains across tax years

**Tax-Optimized** 💡

- Best for: Large positions with significant gains
- Action: Harvest losses elsewhere, offset gains
- Tax Impact: Minimized through strategic timing

## A+ Improvement Roadmap

### Understanding the Roadmap

The A+ Improvement Roadmap shows how to systematically upgrade your portfolio quality.

#### Current State Analysis

```
Current Portfolio Composition:
• A+ Holdings: 15% (Target: 40%)
• A Holdings: 25%
• B Holdings: 35%
• C Holdings: 20%
• D/F Holdings: 5%

Gap to Target: -25% A+ allocation
```

#### Phased Implementation Plan

**Phase 1: Exit Poor Performers (Months 1-3)** 🔴

```
Priority Exits:
1. Ticker ABC (Grade F) → Replace with A+ Alternative XYZ
   Expected improvement: +$1,200/year

2. Ticker DEF (Grade D) → Replace with A+ Alternative UVW
   Expected improvement: +$800/year
```

**Phase 2: Upgrade Average Holdings (Months 4-6)** 🟡

```
Upgrade Targets:
1. Ticker GHI (Grade C) → Replace with A+ Alternative RST
   Expected improvement: +$600/year

2. Ticker JKL (Grade C) → Replace with A+ Alternative MNO
   Expected improvement: +$500/year
```

**Phase 3: Optimize Good Holdings (Months 7-12)** 🟢

```
Optimization Opportunities:
1. Ticker PQR (Grade B) → Consider A+ Alternative if cost-effective
   Expected improvement: +$300/year
```

#### Expected Outcomes

After full implementation:

```
Target Portfolio Composition:
• A+ Holdings: 40% ⬆️ (+25%)
• A Holdings: 35% ⬆️ (+10%)
• B Holdings: 20% ⬇️ (-15%)
• C Holdings: 5% ⬇️ (-15%)
• D/F Holdings: 0% ⬇️ (-5%)

Expected Annual Benefit: +$3,400/year
```

(The report has no "Portfolio Health Score" field — see the note under
Portfolio Dashboard above.)

## Position Sizing Recommendations

### Understanding Position Sizing

Position sizing determines what percentage of your portfolio each holding should represent.

#### Sizing Actions

**🟢 HOLD**: Current size is optimal

```
Current: 5.2%
Recommended: 5.0%
Action: No change needed
```

**🔵 ADD**: Position is underweight

```
Current: 2.1%
Recommended: 5.0%
Action: Add $2,900 to reach target (on $100k portfolio)
```

**🟡 TRIM**: Position is overweight

```
Current: 12.5%
Recommended: 8.0%
Action: Sell $4,500 to reach target (on $100k portfolio)
```

**🔴 EXIT**: Position should be eliminated

```
Current: 3.2%
Recommended: 0%
Action: Sell entire position ($3,200 on $100k portfolio)
Reason: Grade F, better alternatives available
```

### Concentration Limits

The system defines concentration limits in two separate `ConcentrationLimits`
config classes, which don't fully agree with each other, and there is no
"High-Risk Asset" or "Total Alternatives" limit anywhere in the codebase:

| Limit Type | Maximum | Purpose |
|------------|---------|---------|
| Single Stock | 20% (`quantitative/risk_metrics.py`) or 10% (`schemas/quantitative/risk.py`) | Avoid company-specific risk |
| Single Sector | 30% | Diversify across economy |
| Top 5 Positions | 60% (`risk_metrics.py` only) | Avoid concentration in a handful of holdings |
| Minimum Positions | 5 (`risk_metrics.py`) or 10 (`schemas/quantitative/risk.py`) | Ensure baseline diversification |

## Taking Action on Recommendations

### Step-by-Step Implementation

#### 1. Review the HTML Report

Open `output/portfolio/portfolio_review_fr.html` in your browser:

- Read the portfolio dashboard
- Review each holding's analysis
- Note all recommended actions

#### 2. Prioritize Actions

Create your action list:

```
High Priority (This Month):
☐ Exit: Ticker ABC (Grade F)
☐ Trim: Ticker DEF (12% → 8%)
☐ Add: Ticker GHI (2% → 5%)

Medium Priority (Next Quarter):
☐ Replace: Ticker JKL with A+ alternative
☐ Review: Ticker MNO (stale data)

Low Priority (Next 6 Months):
☐ Optimize: Consider A+ alternatives for B-grade holdings
```

#### 3. Execute Trades

For each action:

1. **Check current prices** against buy/sell targets
2. **Set limit orders** at recommended price levels
3. **Review a holding** when it crosses its protection level; do not place that level as a stop-loss
4. **Document trades** for tax records

#### 4. Monitor and Adjust

- **Weekly**: Check if limit orders executed
- **Monthly**: Review portfolio vs targets
- **Quarterly**: Re-run full analysis
- **Annually**: Reassess overall strategy

### Tax Considerations

**Tax-Advantaged Accounts** (IRA, 401k, Roth IRA):

- ✅ No immediate tax impact
- ✅ Execute swaps immediately
- ✅ Rebalance freely

**Taxable Accounts**:

- ⚠️ Capital gains tax applies
- 💡 Harvest losses to offset gains
- 💡 Hold > 1 year for long-term rates
- 💡 Consider tax-loss harvesting in December

## Data Quality and Sources

### Understanding Data Freshness

Each holding shows data freshness indicators:

**🟢 Fresh** (< 7 days old)

```
Data as of: 2025-10-26
Status: Fresh ✅
Confidence: 95%
```

**🟡 Recent** (7-30 days old)

```
Data as of: 2025-10-15
Status: Recent ⚠️
Confidence: 85%
```

**🔴 Stale** (> 30 days old)

```
Data as of: 2025-09-10
Status: Stale ⚠️⚠️
Confidence: 65% (reduced by 20%)
Action: Manual review recommended
```

### Data Sources

All analysis cites specific sources:

**Stock Analysis**:

- SEC Filings: EDGAR (10-K, 10-Q, 8-K)
- Price Data: Yahoo Finance, Alpha Vantage
- Fundamentals: Company financial statements
- Analyst Ratings: Aggregated consensus

**ETF Analysis**:

- Fund Data: Prospectus, fact sheets
- Holdings: Fund provider websites
- Performance: Yahoo Finance, Morningstar
- Expense Ratios: Official fund documents

**Crypto Analysis**:

- Price Data: Coinbase, Kraken APIs
- Market Data: CoinMarketCap
- Technical Indicators: TradingView
- On-chain Metrics: Blockchain explorers

## Frequently Asked Questions

### Q: How often should I run the analysis?

**A**: Quarterly for most investors, monthly if you're actively managing. Market conditions change, and fresh analysis ensures your decisions are based on current data.

### Q: Should I follow all recommendations immediately?

**A**: No. Prioritize:

1. Exit D/F grade holdings (high priority)
2. Trim overweight positions (medium priority)
3. Add to underweight A+ holdings (medium priority)
4. Optimize B-grade holdings (low priority)

### Q: What if I disagree with a recommendation?

**A**: The analysis is a tool, not a mandate. Consider:

- Your personal risk tolerance
- Tax implications
- Transaction costs
- Your investment thesis
- Time horizon

Use the analysis to inform your decisions, not dictate them.

### Q: How accurate are the price targets?

The target is a scenario. Assess accuracy using dated forecasts, actual
prices over the stated horizon and a comparable total-return benchmark.
The technical protection level is a prompt to review the holding, never a
stop-loss order: see ADR-016 for the measurements behind that.

## Next Steps

After completing your first portfolio analysis:

1. **Learn Deep Analysis**: Understand the [Deep Analysis Crew](../explanations/deep_analysis.md)
2. **Review API Reference**: Browse the [API Documentation](../reference/api/index.md)

## Support and Resources

### Additional Documentation

- **How-to Guides**: [How-to Section](../how-to/index.md)
- **Reference**: [API Reference](../reference/index.md)
- **Explanations**: [Architecture and Concepts](../explanations/index.md)

### Getting Help

- **Issues**: Report bugs or request features on GitHub
- **Questions**: Check the FAQ or developer documentation
- **Updates**: Follow release notes for new features

---

**Version**: 2.0
**Last Updated**: 2025-10-26
