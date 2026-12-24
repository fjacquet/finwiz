"""Refresh the holdings CSV files from the positions table shared with n8n."""

from __future__ import annotations

import csv
import io
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from finwiz.orchestrators.portfolio_holdings_processor import PortfolioInputError
from finwiz.tools.logger import get_logger

logger = get_logger(__name__)

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
_ASSET_CLASSES = ("stock", "etf", "crypto")


def sync_positions(data_dir: Path = DATA_DIR) -> None:
    """Rewrite ``stock.csv``, ``etf.csv`` and ``crypto.csv`` from ``POSITIONS_URL``.

    Does nothing without ``POSITIONS_URL``, or when a ``PORTFOLIO_*_CSV`` variable
    points the run at other files. An unreachable table keeps the current files.

    Raises:
        PortfolioInputError: The request is refused or the table is unusable; nothing is written.
    """
    url = os.getenv("POSITIONS_URL")
    if not url:
        return
    if any(os.getenv(f"PORTFOLIO_{name.upper()}_CSV") for name in _ASSET_CLASSES):
        logger.info("Positions table not read: a PORTFOLIO_*_CSV variable selects other files")
        return
    paths = {name: data_dir / f"{name}.csv" for name in _ASSET_CLASSES}

    try:
        response = httpx.get(url, headers={"X-Positions-Token": os.getenv("POSITIONS_TOKEN", "")}, timeout=15.0)
        if response.is_server_error:
            response.raise_for_status()
    except httpx.HTTPError as e:
        dates = ", ".join(f"{p.name} {datetime.fromtimestamp(p.stat().st_mtime):%Y-%m-%d}" for p in paths.values() if p.exists())
        logger.warning(f"Positions table unreachable ({type(e).__name__}); using the local files, last updated: {dates}")
        return

    contents = _to_csv(_read_rows(response))
    changed = [name for name, text in contents.items() if not paths[name].exists() or paths[name].read_text(encoding="utf-8") != text]
    for name in changed:
        if paths[name].exists():
            shutil.copy2(paths[name], paths[name].with_suffix(".csv.bak"))
        paths[name].write_text(contents[name], encoding="utf-8")
    logger.info(f"Positions table read; files updated: {', '.join(changed) or 'none'}")


def _read_rows(response: httpx.Response) -> list[dict[str, Any]]:
    """Validate the reply as a whole, so that a bad row never leaves half an update."""
    if not response.is_success:
        raise PortfolioInputError(f"Positions table: request refused with status {response.status_code}; check POSITIONS_URL and POSITIONS_TOKEN")
    try:
        rows = response.json()
    except ValueError:
        rows = None
    if not isinstance(rows, list):
        raise PortfolioInputError("Positions table: the reply is not a list of rows")
    if not rows:
        raise PortfolioInputError("Positions table is empty")
    bad = [str(r.get("ticker") or "").strip() or str(r.get("name")) for r in rows if r.get("type") not in _ASSET_CLASSES or not str(r.get("ticker") or "").strip()]
    if bad:
        raise PortfolioInputError(f"Positions table: missing ticker or unknown type (stock, etf, crypto) for: {', '.join(bad)}")
    return rows


def _to_csv(rows: list[dict[str, Any]]) -> dict[str, str]:
    """One CSV text per asset class, in the format the holdings loader reads."""
    contents = {}
    for name in _ASSET_CLASSES:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["Name", "Ticker", "Currency", "Active", "Quantity"])
        for r in rows:
            if r["type"] == name:
                quantity = r.get("quantity")
                writer.writerow(
                    [r.get("name") or "", r["ticker"].strip(), r.get("currency") or "", "false" if r.get("active") is False else "true", "" if quantity is None else quantity]
                )
        contents[name] = out.getvalue()
    return contents
