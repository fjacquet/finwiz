# FinWiz — audit du rapport et refonte proposée

Revue locale du 19 décembre 2026 sur l'exécution abb94ccd188b du 18 décembre. Sources dans output/ et logs/finwiz.log. Aucun cours vérifié auprès d'un fournisseur externe. Les exemples décrivent les fichiers sauvegardés.

## Ce que le rapport permet de conclure

| Contrôle | Constat | Conséquence |
|---|---|---|
| run_summary.json | 71 analyses, 70 valorisations sur 73, 2 dossiers manquants | Distinguer cours, analyse et disponibilité des seuils par ligne |
| finwiz_family_financial_plan.html | 42 actions avec décision, 26 ETF et 5 cryptos en attente | Les 17 ventes et 25 conservations ne décrivent que les actions |
| Fichiers *_enriched.json du 18 décembre | 70 jeux de seuils, dont 25 ETF et 4 cryptos | Les 146 cellules de prix du tableau sont vides malgré ces données |
| VUSA.L | Note finale A dans le JSON, en attente dans le tableau | Le compteur de zéro A/A+ mérite une réconciliation |
| Logs de 21 h 08 min 46 s | 75 résultats chargés, 73 fusionnés, moyenne 0,390 | 0,677 × 42 / 73 ≈ 0,390. Compatible avec 31 zéros artificiels. La moyenne de 42 lignes ne mesure pas le portefeuille |
| Recherche | 36 sous-performants, 6 alternatives, 4 candidats, zéro nouvel ETF dans discovery/a_plus_etfs.json | Identifier les lignes couvertes et la définition de sous-performance. Six alternatives peuvent concerner moins de six positions |
| Suivi technique | 298 appels, 4,07 USD comptabilisés, trois catégories sans tarif, 16 erreurs de longueur à completion.py:704 | Coût partiel et verdict FAIL pour la tarification. Les erreurs peuvent inclure des tentatives répétées |

Le rapport stratégique couvre 72 lignes selon sa propre définition. Afficher la date, le dénominateur et les exclusions de chaque indicateur. Une note D ne démontre aucune sous-performance historique.

## Causes et tests de régression

1. Dans src/finwiz/orchestrators/reporting/data_loading.py, le cache est parcouru avant output/{asset_class}. Le tri par date est local à chaque répertoire. Le premier résultat retenu peut masquer une analyse récente. Tracer le chemin sélectionné par instrument pour vérifier cette hypothèse. Tester un cache ancien et un résultat récent ainsi qu'un instrument absent de la session.
2. La fusion de ce module recopie note et décision mais omet price_targets. Le chemin orchestrators/portfolio_review/merge.py le copie. Alimenter la vue directement depuis un résultat typé par instrument et par exécution. Garder les JSON pour archive et relecture explicite. Tester la conservation des seuils du JSON au HTML.
3. reporting/sections/holdings.py déduit la décision de la note et affiche buy_target_primary comme objectif. Déplacer la décision hors du rendu. Garder la note comme information descriptive. Tester un actif de qualité déjà surpondéré et un actif sans données.
4. quantitative/tactical_pricing.py combine résistance et dérive historique, avec un seuil de protection fondé sur support et volatilité. Les 70 objectifs dépassent le cours et les 70 seuils de vente égalent le stop. Renommer les champs dans la vue. Ne pas transformer ces projections en prix d'entrée ou en prise de bénéfice.
5. Reprendre les tests de provenance du plan du 19 décembre. Vérifier notamment que le 0,84 obtenu sur données de risque vides n'est jamais publié comme une observation.

## Première page proposée

**Quelle décision prendre pour le prochain versement ?** Afficher la devise de référence, le montant disponible, la date des prix et la part non valorisée. Sans mandat ou données fiables, indiquer quelle information manque.

| Décision | Calcul | Condition de révision |
|---|---|---|
| Affecter le versement | Écart positif entre montant cible après versement et valeur détenue, limité au budget disponible | Recalcul après chaque ordre, frais et change inclus |
| Renforcer une action | Fourchette de juste valeur selon scénarios prudent, central et favorable. Prix limite fondé sur scénario prudent et marge de sécurité explicite | Révision des flux, de la dette ou de la thèse |
| Alléger | Excès au-dessus de la bande cible ou rendement attendu devenu insuffisant | Comparer le produit net de cession aux alternatives et à l'inaction |
| Surveiller | Seuil technique, horizon et volatilité | Franchissement déclenche une revue |
| S'abstenir | Données manquantes, avantage trop faible ou risque de concentration | Préciser le prochain événement utile |

Exemple fictif de rééquilibrage. Avec 10 000 € investis, 500 € à placer, une cible de 60 % et 6 100 € détenus dans la poche, le déficit est de 200 €. Afficher les 300 € restants séparément. Si plusieurs déficits dépassent le budget, les répartir au prorata ou selon une priorité documentée.

### Recherche d'idées

- Décomposer les ETF en sous-jacents pour mesurer le cumul avec les actions détenues. Signaler les expositions inconnues. Vérifier d'abord le cumul des grandes capitalisations américaines avec VUSA.L.
- Comparer la poche actions à un indice mondial dividendes réinvestis, dans la même devise et sur les mêmes dates. MSCI ACWI ou FTSE All-World pour pays développés et émergents, MSCI World pour pays développés seuls. S&P 500 pour la poche américaine. Pour le portefeuille entier, pondérer les références par allocation stratégique.
- Pour chaque manque réel, comparer au maximum trois options, y compris renforcer un fonds existant. Trier selon diversification marginale, coût total, écart de suivi, liquidité et contraintes fiscales. Vérifier ISIN, domicile et disponibilité chez le courtier.
- Pour les actions, comparer le rendement attendu après frais à l'indice avec scénarios et hypothèses datées. Pour les ETF diversifiés, privilégier les bandes d'allocation. Pour les cryptos, expliciter un budget de risque séparé.
- Mesurer la performance réelle avec flux et distributions. Sans historique des opérations, ne pas présenter une note comme un rendement. Comparer ensuite les décisions à un versement systématique dans l'indice, frais inclus.

## Simplification par étapes

- [ ] P0 — Figer un jeu de données synthétique avec action, ETF, crypto et échec. Tester la concordance entre synthèse, lignes, archive et seuils. Interdire la substitution silencieuse d'une ancienne session.
- [ ] P0 — Remplacer les fusions concurrentes par une seule construction de vue. Séparer les contrôles de coût des contrôles de publication financière.
- [ ] P1 — Produire la première page hors ligne sans IA. Limiter à trois décisions justifiées, chacune avec montant, alternative, risque et condition de révision. Autoriser zéro décision.
- [ ] P1 — Ajouter allocation cible, devise de consommation, horizon, versements, fiscalité et limites de concentration avant toute personnalisation. Séparer devise de cotation et exposition économique.
- [ ] P2 — Mesurer les modules réellement exécutés sur analyse complète, reprise sur cache, CLI et génération seule. Rechercher aussi les imports dynamiques, exports publics et configurations CrewAI. BacktestingTool et RebalancingHistoryTracker sont surtout réexportés dans src. Vérifier scripts et utilisateurs externes avant suppression.
- [ ] P2 — Comparer une exécution déterministe et une enrichie à données égales. Conserver les appels IA qui apportent un fait sourcé ou une hypothèse vérifiable. Déplacer le reste en annexe facultative.

Critère de réussite — en une minute, comprendre où affecter un versement, quelle position revoir, pourquoi attendre et quelle donnée ferait changer la décision.
