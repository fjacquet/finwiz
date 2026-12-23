"""Data collection for deep analysis using Python tools."""

import json
from datetime import datetime
from typing import TYPE_CHECKING, Any

from finwiz.data.adapters.base_adapter import FundamentalData
from finwiz.data.adapters.crypto.genesis import crypto_age_years
from finwiz.tools.logger import get_logger
from finwiz.tools.standardized_sentiment_tool import get_standardized_sentiment_tool

if TYPE_CHECKING:
    from finwiz.data.crypto_source_orchestrator import CryptoSourceOrchestrator

logger = get_logger(__name__)


def _interpolate_iv(df: Any, target_strike: float) -> float | None:
    """Interpolate impliedVolatility at target_strike from options DataFrame."""
    df = df[df["impliedVolatility"] > 0].sort_values("strike")
    if df.empty:
        return None
    above = df[df["strike"] >= target_strike]
    below = df[df["strike"] <= target_strike]
    if above.empty:
        return float(df.iloc[-1]["impliedVolatility"])
    if below.empty:
        return float(df.iloc[0]["impliedVolatility"])
    lo = below.iloc[-1]
    hi = above.iloc[0]
    if hi["strike"] == lo["strike"]:
        return float(lo["impliedVolatility"])
    weight = (target_strike - lo["strike"]) / (hi["strike"] - lo["strike"])
    return float(lo["impliedVolatility"] * (1 - weight) + hi["impliedVolatility"] * weight)


class DeepAnalysisDataCollector:
    """Collects raw financial data using Python tool calls (not AI agents)."""

    def __init__(self, state: Any) -> None:
        self.state = state
        self.logger = get_logger(self.__class__.__name__)
        self._prefetched_data: dict[str, Any] | None = None

        # Initialize DataSourceOrchestrator for multi-source data acquisition
        from finwiz.data.data_source_orchestrator import DataSourceOrchestrator

        self.data_orchestrator = DataSourceOrchestrator(
            # 3 s per source lost Yahoo for 2 of 7 stocks with four holdings in parallel.
            total_timeout=30.0,
            per_source_timeout=15.0,
            enable_validation=True,
        )

        # Constructed lazily (see _get_crypto_orchestrator) on first crypto use,
        # not here: CryptoSourceOrchestrator() builds CoinGeckoAdapter and
        # KrakenAdapter eagerly, so building it unconditionally in __init__
        # would let a construction failure (missing config, import error) abort
        # a stock- or ETF-only run that never touches crypto (LIVE-5, post-PR
        # review findings.md). Unit tests intercept this by patching the
        # instance attribute directly (mocker.patch.object(collector,
        # "_crypto_orchestrator", ...)), which _get_crypto_orchestrator()
        # respects by skipping construction when the attribute is already set.
        self._crypto_orchestrator: CryptoSourceOrchestrator | None = None

    def _get_crypto_orchestrator(self) -> "CryptoSourceOrchestrator":
        """Return the crypto source orchestrator, constructing it on first use."""
        if self._crypto_orchestrator is None:
            from finwiz.data.crypto_source_orchestrator import CryptoSourceOrchestrator

            self._crypto_orchestrator = CryptoSourceOrchestrator()
        return self._crypto_orchestrator

    def collect_data(
        self,
        ticker: str,
        asset_class: str,
        batch_enabled: bool = False,
        prefetched_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Python directly calls tools to collect raw financial data.

        Ensures 100% reliable data collection - agents can't "forget" to run tools.
        Python gets raw facts (current_price=150.0, roe=0.25) for scoring.

        Args:
            ticker: Ticker symbol
            asset_class: Asset class (stock/etf/crypto)
            batch_enabled: Whether batch mode is enabled
            prefetched_data: Batch-prefetched data dict (from BatchDataPreFetcher)

        Returns:
            Dictionary with raw metrics for Python scoring
        """
        self._prefetched_data = prefetched_data
        self.logger.info(f"🐍 Python collecting data for {ticker} ({asset_class})")

        collected_data = {
            "ticker": ticker,
            "asset_class": asset_class,
            "collection_timestamp": self.state.full_date,
        }

        # Step 0: Basic ticker info
        collected_data = self._collect_ticker_info(ticker, collected_data)

        # Step 0.5: Asset-specific data
        collected_data = self._collect_asset_specific_data(ticker, asset_class, collected_data)

        # Step 1: Quantitative analysis
        collected_data = self._collect_quantitative_data(ticker, asset_class, collected_data)

        # Step 2: Sentiment analysis
        collected_data = self._collect_sentiment_data(ticker, asset_class, collected_data)

        # Step 3: SEC analysis (stocks only)
        if asset_class.lower() == "stock":
            collected_data = self._collect_sec_data(ticker, collected_data)

        # Flatten nested structures for Python scorer
        flattened = self.flatten_collected_data(collected_data)

        # Fetch options IV for probability computation (stocks/ETFs only, fails silently)
        if asset_class.lower() in ("stock", "etf") and flattened.get("current_price"):
            self._collect_options_iv(ticker, float(flattened["current_price"]), flattened)

        # ADR-011: expose Close price history for tactical pricing (all asset classes, fails silently)
        self._collect_price_history(ticker, flattened)

        self.logger.info(f"✅ Python collected {len(flattened)} fields: {list(flattened.keys())[:10]}")
        return flattened

    def _collect_ticker_info(self, ticker: str, collected_data: dict[str, Any]) -> dict[str, Any]:
        """Collect basic ticker info from Yahoo Finance or prefetched data."""
        # Use prefetched data if available for this ticker
        if self._prefetched_data and ticker in self._prefetched_data:
            yf_data = self._prefetched_data[ticker].get("yahoo_finance", {})
            if yf_data and not yf_data.get("failed", False):
                self.logger.info(f"⚡ Using prefetched Yahoo Finance data for {ticker}")
                if "current_price" in yf_data:
                    collected_data["current_price"] = yf_data["current_price"]
                collected_data["ticker_info"] = yf_data
                collected_data["ticker_info"]["data_source"] = "prefetched"
                return collected_data

        from crewai_custom_tools import YahooFinanceTickerInfoTool
        from crewai_custom_tools.core.results import parse_tool_result

        try:
            self.logger.info(f"🐍 Calling YahooFinanceTickerInfoTool for {ticker}")
            ticker_tool = YahooFinanceTickerInfoTool()
            ticker_result = parse_tool_result(ticker_tool._run(ticker=ticker))

            if "current_price" in ticker_result:
                collected_data["current_price"] = ticker_result["current_price"]
                self.logger.info(f"✅ Got current_price: {ticker_result['current_price']}")

            collected_data["ticker_info"] = ticker_result

        except Exception as e:
            self.logger.error(f"❌ Ticker info failed: {e}", exc_info=True)
            collected_data["ticker_info"] = {}

        return collected_data

    def _collect_asset_specific_data(self, ticker: str, asset_class: str, collected_data: dict[str, Any]) -> dict[str, Any]:
        """Collect asset-specific data based on asset class."""
        try:
            if asset_class.lower() == "crypto":
                return self._collect_crypto_data(ticker, collected_data)
            elif asset_class.lower() == "stock":
                return self._collect_stock_data(ticker, collected_data)
            elif asset_class.lower() == "etf":
                return self._collect_etf_data(ticker, collected_data)
        except Exception as e:
            self.logger.error(f"❌ Asset-specific data collection failed: {e}", exc_info=True)
            if asset_class.lower() == "crypto":
                collected_data["volume_24h"] = None
                collected_data["age_years"] = None
                collected_data["market_cap"] = None
                collected_data["crypto_info"] = {}
            elif asset_class.lower() == "etf":
                collected_data["expense_ratio"] = None
            else:
                collected_data["company_info"] = {}

        return collected_data

    def _collect_crypto_data(self, ticker: str, collected_data: dict[str, Any]) -> dict[str, Any]:
        """Collect crypto market data from CoinGecko, yfinance and Kraken.

        Anything no source could resolve stays None. It is never replaced by a
        plausible-looking constant: a fabricated market cap is indistinguishable
        from a real one downstream, and 80% of the crypto fundamental score is
        built from these fields.
        """
        self.logger.info(f"🐍 Resolving crypto market data for {ticker}")
        yfinance_price = collected_data.get("current_price")

        try:
            resolved = self._get_crypto_orchestrator().fetch(ticker, yfinance_price=yfinance_price)
        except Exception as e:
            self.logger.error(f"❌ Crypto source orchestration failed for {ticker}: {e}", exc_info=True)
            collected_data.update({"market_cap": None, "volume_24h": None, "circulating_supply": None, "max_supply": None, "age_years": crypto_age_years(ticker)})
            collected_data["crypto_info"] = {"error": str(e)}
            return collected_data

        collected_data["market_cap"] = resolved.market_cap
        collected_data["volume_24h"] = resolved.volume_24h
        collected_data["circulating_supply"] = resolved.circulating_supply
        collected_data["max_supply"] = resolved.max_supply
        collected_data["age_years"] = crypto_age_years(ticker)

        if resolved.price is not None:
            collected_data["current_price"] = resolved.price

        collected_data["crypto_info"] = {
            "lineage": resolved.lineage.to_dict(),
            "confidence": resolved.confidence,
            "sources_succeeded": resolved.sources_succeeded,
            "sources_failed": resolved.sources_failed,
            "warnings": resolved.warnings,
            "price_divergence_pct": resolved.price_divergence_pct,
        }

        # flatten_collected_data() only keeps top-level scalars and a fixed list of
        # nested sections — "crypto_info" is neither, so it never reached any
        # consumer (scorer, export, report). Mirror the fields an operator needs
        # as scalars too. None of this replaces a real measurement; it only
        # records where each measurement came from.
        collected_data["crypto_confidence"] = resolved.confidence
        collected_data["crypto_price_divergence_pct"] = resolved.price_divergence_pct
        collected_data["crypto_price_source"] = resolved.lineage.price_source
        collected_data["crypto_market_cap_source"] = resolved.lineage.market_cap_source
        collected_data["crypto_volume_24h_source"] = resolved.lineage.volume_24h_source
        collected_data["crypto_supply_source"] = resolved.lineage.supply_source
        collected_data["crypto_sources_succeeded"] = ",".join(resolved.sources_succeeded) if resolved.sources_succeeded else None
        collected_data["crypto_sources_failed"] = ",".join(resolved.sources_failed) if resolved.sources_failed else None
        collected_data["crypto_warnings"] = "; ".join(resolved.warnings) if resolved.warnings else None

        self.logger.info(
            f"✅ Crypto data for {ticker}: market_cap={resolved.market_cap}, volume_24h={resolved.volume_24h}, "
            f"age_years={collected_data['age_years']}, confidence={resolved.confidence:.2f}"
        )
        return collected_data

    def _collect_stock_data(self, ticker: str, collected_data: dict[str, Any]) -> dict[str, Any]:
        """Collect stock-specific fundamental data using DataSourceOrchestrator."""
        import asyncio

        from crewai_custom_tools import YahooFinanceCompanyInfoTool
        from crewai_custom_tools.core.results import parse_tool_result

        self.logger.info(f"🐍 Using DataSourceOrchestrator for {ticker} fundamental data")

        try:
            # Always use asyncio.run() when called from sync context (thread pool)
            # The caller (analyze_single_sync) runs in ThreadPoolExecutor, so no event loop exists
            orchestration_result = asyncio.run(self.data_orchestrator.get_fundamental_data(ticker))

            # Write None explicitly. An absent key would be refilled while flattening
            # from ticker_info, whose raw debt_to_equity is a percentage (450, not 4.5).
            collected_data["roe"] = orchestration_result.return_on_equity
            collected_data["debt_to_equity"] = orchestration_result.debt_to_equity
            collected_data["revenue_growth"] = orchestration_result.revenue_growth
            collected_data["profit_margin"] = orchestration_result.profit_margin

            collected_data["data_lineage"] = orchestration_result.lineage.to_dict()
            collected_data["data_confidence"] = orchestration_result.confidence

        except Exception as orch_error:
            self.logger.error(f"❌ DataSourceOrchestrator failed: {orch_error}", exc_info=True)
            # Fallback to Yahoo Finance. None first, for the same reason, in case it fails too.
            collected_data.update(roe=None, debt_to_equity=None, revenue_growth=None, profit_margin=None)
            company_tool = YahooFinanceCompanyInfoTool()
            company_result = parse_tool_result(company_tool._run(ticker=ticker))

            metrics = company_result.get("financial_metrics", {})
            keys = ("return_on_equity", "debt_to_equity", "revenue_growth", "profit_margin")
            # The tool writes "N/A" for a missing figure.
            found = {key: metrics[key] if isinstance(metrics.get(key), int | float) else None for key in keys}
            data = FundamentalData(ticker=ticker, source="yfinance", timestamp=datetime.now(), confidence=0.0, **found)
            if discarded := data.discard_implausible():
                self.logger.warning(f"Discarded implausible {', '.join(discarded)} for {ticker}")
            collected_data["roe"] = data.return_on_equity
            for key in keys[1:]:
                collected_data[key] = getattr(data, key)

            collected_data["company_info"] = company_result

        return collected_data

    def _collect_etf_data(self, ticker: str, collected_data: dict[str, Any]) -> dict[str, Any]:
        """Collect ETF-specific data, with fallback for European ETFs missing expense_ratio."""
        from finwiz.quantitative.etf.etf_expense_fallback import get_fallback_expense_ratio

        self.logger.info(f"Collecting ETF-specific data for {ticker}")

        # Try to extract expense_ratio from ticker_info (yfinance)
        expense_ratio = None
        if "ticker_info" in collected_data and isinstance(collected_data["ticker_info"], dict):
            raw_ratio = collected_data["ticker_info"].get("expense_ratio")
            if raw_ratio is not None and raw_ratio != "N/A":
                try:
                    expense_ratio = float(raw_ratio)
                except (ValueError, TypeError):
                    pass

        # Fallback to YAML config for European ETFs
        if expense_ratio is None:
            expense_ratio = get_fallback_expense_ratio(ticker)
            if expense_ratio is not None:
                self.logger.info(f"Using fallback expense_ratio for {ticker}: {expense_ratio}")

        if expense_ratio is not None:
            collected_data["expense_ratio"] = expense_ratio

        return collected_data

    def _collect_quantitative_data(self, ticker: str, asset_class: str, collected_data: dict[str, Any]) -> dict[str, Any]:
        """Collect quantitative analysis data."""
        from finwiz.tools.quantitative_analysis_tool import QuantitativeAnalysisTool

        try:
            self.logger.info(f"🐍 Calling QuantitativeAnalysisTool for {ticker}")
            quant_tool = QuantitativeAnalysisTool()
            quant_result = quant_tool._run(symbol=ticker, asset_class=asset_class, analysis_type="comprehensive", timeframe="1y", strategy="sma_crossover")

            # Handle different response types
            if isinstance(quant_result, dict):
                quant_data = quant_result
            elif isinstance(quant_result, str):
                # Check if it's valid JSON (starts with { or [)
                stripped = quant_result.strip()
                if stripped and (stripped.startswith("{") or stripped.startswith("[")):
                    quant_data = json.loads(stripped)
                else:
                    # Plain text error message from tool
                    self.logger.warning(f"⚠️ Quantitative tool returned non-JSON: {quant_result[:100]}")
                    quant_data = {"error": quant_result, "symbol": ticker}
            else:
                quant_data = {}

            collected_data["quantitative_analysis"] = quant_data
            if "error" not in quant_data:
                self.logger.info(f"✅ Got quantitative data with keys: {list(quant_data.keys())[:5]}")

        except Exception as e:
            self.logger.error(f"❌ Quantitative analysis failed: {e}", exc_info=True)
            collected_data["quantitative_analysis"] = {}

        return collected_data

    def _collect_sentiment_data(self, ticker: str, asset_class: str, collected_data: dict[str, Any]) -> dict[str, Any]:
        """Collect sentiment analysis data using StandardizedSentimentAnalysisTool."""
        # Normalize asset_class to the tool's Literal["stock","etf","crypto"]
        _asset_class = asset_class.lower() if asset_class else "stock"
        if _asset_class not in ("stock", "etf", "crypto"):
            self.logger.warning(f"Unexpected asset_class '{_asset_class}' — normalizing to 'stock'")
            _asset_class = "stock"

        try:
            self.logger.info(f"🐍 Calling StandardizedSentimentAnalysisTool for {ticker}")
            result = get_standardized_sentiment_tool()._run(symbol=ticker, asset_class=_asset_class, max_articles=20, days_back=30)

            score = float(result.get("weighted_score", result.get("mean_score", 0.0)) or 0.0)
            counts = result.get("counts") or {}
            total = max(1, sum(counts.values()))
            collected_data["sentiment_score"] = score
            collected_data["overall_sentiment"] = "positive" if score > 0.1 else "negative" if score < -0.1 else "neutral"
            # kept for the collector output contract; DeepAnalysisScorer derives its own confidence from news_sentiment
            collected_data["sentiment_confidence"] = round(max(counts.values(), default=0) / total, 2)
            collected_data["sentiment_analysis"] = result
            self.logger.info(f"✅ Got sentiment: score={score:.3f}")

        except Exception as e:
            self.logger.error(f"❌ Sentiment analysis failed: {e}", exc_info=True)
            collected_data["sentiment_analysis"] = {}
            collected_data["sentiment_score"] = 0.0

        return collected_data

    def _collect_sec_data(self, ticker: str, collected_data: dict[str, Any]) -> dict[str, Any]:
        """Collect SEC filing data for stocks."""
        from finwiz.tools.enhanced_sec_tool import EnhancedSECAnalysisTool

        try:
            self.logger.info(f"🐍 Calling SEC Analysis for {ticker}")
            sec_tool = EnhancedSECAnalysisTool()
            sec_result = sec_tool._run(
                ticker=ticker,
                form_type="10-K",
                sections=["Item 1", "Item 1A", "Item 7"],
                risk_assessment=True,
                include_perplexity=False,
            )

            if isinstance(sec_result, str):
                if sec_result.startswith("Error:") or sec_result.startswith("No SEC"):
                    collected_data["sec_analysis"] = {"error": sec_result}
                else:
                    collected_data["sec_analysis"] = {"analysis_text": sec_result}
            else:
                collected_data["sec_analysis"] = sec_result

        except Exception as e:
            self.logger.error(f"❌ SEC analysis failed: {e}", exc_info=True)
            collected_data["sec_analysis"] = {}

        return collected_data

    def _collect_options_iv(self, ticker: str, current_price: float, raw_data: dict[str, Any]) -> None:
        """Fetch implied volatility at bull/bear thresholds. Fails silently if unavailable."""
        try:
            from datetime import datetime, timedelta

            import yfinance as yf

            tk = yf.Ticker(ticker)
            expirations = tk.options
            if not expirations:
                return

            # Pick expiry closest to 90 days out
            target = datetime.now() + timedelta(days=90)
            expiry = min(expirations, key=lambda d: abs(datetime.strptime(d, "%Y-%m-%d") - target))
            T = (datetime.strptime(expiry, "%Y-%m-%d") - datetime.now()).days / 365.0
            # The report says "about 3 months": an expiry far from that would be mislabelled.
            if not 45 / 365.0 <= T <= 180 / 365.0:
                return

            chain = tk.option_chain(expiry)
            bull_strike = current_price * 1.20
            bear_strike = current_price * 0.85

            bull_iv = _interpolate_iv(chain.calls, bull_strike)
            bear_iv = _interpolate_iv(chain.puts, bear_strike)

            if bull_iv and bear_iv:
                raw_data["options_bull_iv"] = bull_iv
                raw_data["options_bear_iv"] = bear_iv
                raw_data["options_T"] = T
                self.logger.info(f"✅ Options IV fetched for {ticker}: bull_iv={bull_iv:.3f}, bear_iv={bear_iv:.3f}, T={T:.2f}y")
        except Exception as exc:
            self.logger.warning(f"Options IV fetch skipped for {ticker}: {exc}")

    def _collect_price_history(self, ticker: str, raw_data: dict[str, Any]) -> None:
        """Fetch 1y daily Close prices and expose as raw_data["price_history"] (pd.Series).

        Reuses the cached HistoricalDataManager — no duplicate yfinance network call when
        _collect_quantitative_data already fetched for the same ticker/period.
        Fails silently: price_history simply remains absent from raw_data.
        """
        try:
            from datetime import datetime, timedelta

            from finwiz.quantitative.data import get_historical_data_manager

            end_date = datetime.now()
            start_date = end_date - timedelta(days=365)
            data_manager = get_historical_data_manager()
            hist = data_manager.fetch_historical_data(ticker, start_date, end_date)
            if hist is None or hist.empty:
                return
            close_col = "Close" if "Close" in hist.columns else hist.columns[0]
            closes = hist[close_col].dropna()
            if closes.empty:
                return
            raw_data["price_history"] = closes
            self.logger.debug(f"price_history exposed for {ticker}: {len(closes)} days")
        except Exception as exc:
            self.logger.warning(f"price_history fetch skipped for {ticker}: {exc}")

    def flatten_collected_data(self, data: dict[str, Any]) -> dict[str, Any]:
        """
        Flatten nested tool output structures for Python scorer.

        The scorer expects flat dict with fields like: current_price, roe, volatility, beta.
        """
        flattened = {}

        # Keep top-level primitives
        for key, value in data.items():
            if key not in ["ticker_info", "company_info", "quantitative_analysis", "sec_analysis", "sentiment_analysis", "ticker_validation"]:
                if isinstance(value, (int, float, str, bool, type(None))):
                    flattened[key] = value

        # First, extract fundamental beta from ticker_info (yfinance source)
        yfinance_beta = None
        if "ticker_info" in data and isinstance(data["ticker_info"], dict):
            if currency := data["ticker_info"].get("currency"):
                flattened["currency"] = currency
            yfinance_beta = data["ticker_info"].get("beta")
            if yfinance_beta is not None and yfinance_beta != "N/A":
                flattened["beta"] = yfinance_beta
                self.logger.debug(f"Using yfinance fundamental beta: {yfinance_beta}")

        # Extract from quantitative_analysis
        if "quantitative_analysis" in data and isinstance(data["quantitative_analysis"], dict):
            quant = data["quantitative_analysis"]

            if "performance_metrics" in quant and isinstance(quant["performance_metrics"], dict):
                perf = quant["performance_metrics"]
                for field in ["volatility", "max_drawdown", "sharpe_ratio", "total_return"]:
                    if field in perf and perf[field] is not None:
                        flattened[field] = perf[field]

                # Use calculated beta ONLY if yfinance beta was not available
                calc_beta = perf.get("beta")
                if calc_beta is not None and "beta" not in flattened:
                    flattened["beta"] = calc_beta
                    self.logger.debug(f"Using calculated beta: {calc_beta}")

            if "technical_analysis" in quant and isinstance(quant["technical_analysis"], dict):
                tech = quant["technical_analysis"]
                if "technical_indicators" in tech and isinstance(tech["technical_indicators"], dict):
                    indicators = tech["technical_indicators"]
                    for field in ["rsi", "macd", "macd_signal", "moving_avg_50", "moving_avg_200", "sma_50", "sma_200"]:
                        if field in indicators and indicators[field] is not None:
                            flattened[field] = indicators[field]

                    # Map alternative naming
                    if "sma_50" in flattened and "moving_avg_50" not in flattened:
                        flattened["moving_avg_50"] = flattened["sma_50"]
                    if "sma_200" in flattened and "moving_avg_200" not in flattened:
                        flattened["moving_avg_200"] = flattened["sma_200"]

        # Third fallback: compute beta from 1y daily returns vs benchmark.
        # For crypto, leave beta as None (equity-style beta is not meaningful);
        # the scorer treats crypto beta as optional.
        if "beta" not in flattened:
            ticker = data.get("ticker")
            asset_class = (data.get("asset_class") or "").lower()
            if ticker and asset_class in ("stock", "etf"):
                computed = self._compute_benchmark_beta(ticker, asset_class)
                if computed is not None:
                    flattened["beta"] = computed
                    self.logger.info(f"Computed fallback beta for {ticker} vs benchmark: {computed:.3f}")

        # Process nested sections
        for section in ["ticker_info", "company_info", "quantitative_analysis", "sec_analysis", "sentiment_analysis"]:
            if section in data and isinstance(data[section], dict):
                self._flatten_recursive(data[section], flattened)

        # Ensure expense_ratio is extracted from ticker_info if not already present
        if "expense_ratio" not in flattened and "ticker_info" in data and isinstance(data["ticker_info"], dict):
            raw_ratio = data["ticker_info"].get("expense_ratio")
            if raw_ratio is not None and raw_ratio != "N/A":
                try:
                    flattened["expense_ratio"] = float(raw_ratio)
                except (ValueError, TypeError):
                    pass

        return flattened

    # Benchmark tickers for beta regression fallback.  Mapping is by listing
    # suffix — reliable enough without a currency lookup, and the .SW/.DE/.PA
    # listings are the ones that actually lack a yfinance `beta` today.
    _BETA_BENCHMARK_US = "^GSPC"
    _BETA_BENCHMARK_EU = "^STOXX50E"
    _BETA_BENCHMARK_JP = "^N225"

    @classmethod
    def _benchmark_for_ticker(cls, ticker: str) -> str:
        """Pick a market benchmark for regression-based beta by listing suffix."""
        suffix = ticker.split(".")[-1].upper() if "." in ticker else ""
        eu_suffixes = {"SW", "DE", "DU", "PA", "AS", "MI", "MC", "L", "BR", "LS", "VI"}
        if suffix in eu_suffixes:
            return cls._BETA_BENCHMARK_EU
        if suffix in {"T", "JP"}:
            return cls._BETA_BENCHMARK_JP
        return cls._BETA_BENCHMARK_US

    def _compute_benchmark_beta(self, ticker: str, asset_class: str) -> float | None:
        """Regression-based beta fallback (1y daily returns vs market benchmark).

        Returns None on any failure — caller keeps `beta` absent and the scorer
        treats that as a data-quality issue rather than silently defaulting to 0.0.
        """
        try:
            import yfinance as yf

            from finwiz.quantitative.risk.risk_metrics import calculate_beta

            benchmark = self._benchmark_for_ticker(ticker)
            hist = yf.download(
                [ticker, benchmark],
                period="1y",
                interval="1d",
                progress=False,
                auto_adjust=True,
                group_by="ticker",
                threads=False,
            )
            if hist is None or hist.empty:
                return None

            # yfinance returns a MultiIndex column frame when multiple tickers
            # are requested; pick Close for each.
            try:
                ticker_close = hist[ticker]["Close"].dropna()
                bench_close = hist[benchmark]["Close"].dropna()
            except (KeyError, AttributeError):
                return None

            # Align on the intersection of trading days.
            aligned = ticker_close.to_frame("a").join(bench_close.to_frame("b"), how="inner").dropna()
            if len(aligned) < 60:  # need ~3 months of overlap for a stable beta
                self.logger.debug(f"Beta fallback: only {len(aligned)} aligned days for {ticker}, skipping")
                return None

            ticker_returns = aligned["a"].pct_change().dropna()
            bench_returns = aligned["b"].pct_change().dropna()
            beta = calculate_beta(ticker_returns, bench_returns)
            if beta == 0.0 or beta is None:  # calculate_beta returns 0.0 on NaN/empty
                return None
            return float(beta)
        except Exception as e:
            self.logger.debug(f"Benchmark-beta fallback failed for {ticker} ({asset_class}): {e}")
            return None

    def _flatten_recursive(self, obj: Any, target: dict[str, Any]) -> None:
        """Recursively flatten nested dict structures.

        ``backtest_result`` and ``quantitative_recommendation`` are skipped
        entirely, not just de-prioritized. Both carry fields that share a
        name with the sanctioned, fractional-scale source
        (``performance_metrics``) -- ``max_drawdown``, ``volatility``,
        ``total_return`` -- but ``backtest_result``'s are percent-scaled
        (``backtesting_performance.py:246``), and
        ``quantitative_recommendation.risk_metrics`` mirrors whichever of the
        two ``generate_recommendation`` picked (currently backtest-only, see
        Task 15). When ``performance_metrics`` is absent (that sub-analysis
        failed), "first key wins" would otherwise let one of these
        percent-scaled duplicates through, and a downstream consumer
        comparing it against fractional thresholds (``risk_scorer.py``) would
        silently score, e.g., a -3% drawdown as if it were -300%. Neither
        section has any field this method is relied on to extract today --
        volatility/max_drawdown/sharpe_ratio/total_return/beta come from the
        targeted ``performance_metrics`` extraction above, so skipping these
        two sections loses nothing. See Task 15 review round 2 (Ruling 30).
        """
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key in ["meta", "metadata", "raw_data", "debug_info", "backtest_result", "quantitative_recommendation"]:
                    continue

                if isinstance(value, (int, float, str, bool, type(None))):
                    if key not in target:
                        target[key] = value
                elif isinstance(value, dict):
                    self._flatten_recursive(value, target)
                elif isinstance(value, list) and len(value) == 1 and isinstance(value[0], dict):
                    self._flatten_recursive(value[0], target)
