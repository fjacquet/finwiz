# tests/

- Fixtures use Faker for data generation (`tests/fixtures/`)
- Shared fixtures in `tests/conftest.py` (stock_data, etf_data, crypto_data, etc.)
- The unittest.mock ban is enforced statically — by ruff and by
  `make check-unittest-mock`. (`tests/conftest_unittest_blocker.py` exists but
  nothing loads it; pytest auto-loads only files named exactly `conftest.py`.)
- Markers: `integration`, `unit`, `slow`, `asyncio`, `performance`, `benchmark`, `crew`, `flow`
- Default pytest run excludes integration tests (`-m "not integration"`)
- Coverage reports to `htmlcov/`, minimum 65%
- `@pytest.mark.anyio` tests are collected **twice** (asyncio + trio backends). When
  reconciling a test-count change, multiply anyio tests by 2 before comparing.
- A class-level `@pytest.mark.skip` can be hiding a *broken fixture*, not a deferred
  judgement. Before trusting one, delete the marker and run: 20 "skipped" Perplexity
  tests were erroring at setup (PR #215).
