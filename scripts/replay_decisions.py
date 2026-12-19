"""Rebuild only the decision brief from an existing local run, without provider calls."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from finwiz.flow_state import FinwizState
from finwiz.orchestrators.reporting_orchestrator import ReportingOrchestrator
from finwiz.reporting.sections.decision_summary import decision_page
from finwiz.schemas.decisions import DecisionInputs
from finwiz.schemas.portfolio_review import PortfolioReview
from finwiz.schemas.run_summary import RunSummary


def replay(root: Path) -> tuple[PortfolioReview, str]:
    summary = RunSummary.model_validate_json((root / "run_summary.json").read_text())
    reader = ReportingOrchestrator(FinwizState())
    review = reader._convert_to_portfolio_review(json.loads((root / "portfolio/portfolio_review.json").read_text()))
    start, finish = summary.started_at, summary.finished_at
    if start is None or review.as_of.tzinfo is None or not start <= review.as_of <= finish:
        raise ValueError("Portfolio snapshot outside the selected run")
    if Path(summary.run_id).name != summary.run_id:
        raise ValueError("Invalid run identifier")
    events = (root / "run_ledger" / f"{summary.run_id}.jsonl").read_text().splitlines()
    emitted = {e["ticker"] for line in events if (e := json.loads(line))["run_id"] == summary.run_id and e["stage"] == "emit" and e["outcome"] == "ok"}
    selected = {}
    legacy = 0
    changed = 0
    comparable = 0
    for h in review.holdings:
        path = root / h.asset_class / f"{h.ticker}_enriched.json"
        if h.ticker not in emitted or not path.is_file():
            continue
        data = json.loads(path.read_text())
        if data.get("asset_class") != h.asset_class or data.get("ticker") != h.ticker:
            continue
        if data.get("run_id"):
            if data["run_id"] != summary.run_id:
                continue
        else:
            # Pre-run-id exports wrote analysis_date as naive UTC.
            stamp = datetime.fromisoformat(data["analysis_date"])
            if not start <= (stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC)) <= finish:
                continue
            legacy += 1
        quantitative = data.get("quantitative") or {}
        if quantitative.get("grade") and data.get("final_grade") != "N/A":
            comparable += 1
            changed += quantitative["grade"] != data["final_grade"]
        selected[h.ticker] = dict(data, grade=data["final_grade"], composite_score=data["final_score"], recommendation=data["final_recommendation"])
    results = reader._transform_deep_analysis_results(selected, total=len(review.holdings))
    reader._merge_deep_analysis_into_portfolio(review, results)
    note = f"Relecture du {start:%d.%m.%Y} · {summary.run_id}."
    if legacy:
        note += f" {legacy} archives sans identifiant, rapprochées par classe, date UTC et journal. Provenance des hypothèses de risque non vérifiable."
    if comparable:
        note += f" Après synthèse, {changed} notes sur {comparable} diffèrent de la note quantitative initiale."
    if summary.cost.available and not summary.cost.cost_known:
        note += f" Coût IA partiel de l’analyse d’origine — {summary.cost.total_usd:.2f} USD. Relecture sans appel IA."
    return review, note


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("output"))
    parser.add_argument("--inputs", type=Path, help="Optional private decision inputs JSON")
    args = parser.parse_args()
    review, note = replay(args.root)
    inputs = DecisionInputs.model_validate_json(args.inputs.read_text()) if args.inputs else DecisionInputs()
    path = args.root / "finwiz_decisions_replay.html"
    path.write_text(decision_page(review, inputs, provenance=note), encoding="utf-8")
    print(path, note)


if __name__ == "__main__":
    main()
