"""Unit tests for MetricsRepository ABC and InMemoryMetricsRepository.

Reference: plan.md:2.2 (Repository Pattern)
"""

from datetime import datetime, timedelta, timezone

import pytest

from src.valuation_context.domain.financial_metrics import (
    FinancialMetrics,
    MetricTimestamp,
)
from src.valuation_context.repository import (
    InMemoryMetricsRepository,
    MetricsRepository,
)
from tests.unit.valuation_context.conftest import make_metrics

pytestmark = pytest.mark.spec("metrics-repository")

# ===========================================================================
# MetricsRepository ABC
# ===========================================================================


class TestMetricsRepositoryABC:
    """The ABC must enforce all three abstract methods."""

    def test_incomplete_subclass_raises_type_error_missing_all(self):
        class Incomplete(MetricsRepository):
            pass  # missing all three methods

        with pytest.raises(TypeError):
            Incomplete()  # type: ignore[abstract]

    def test_incomplete_subclass_raises_type_error_missing_save(self):
        class MissingSave(MetricsRepository):
            def get_latest(self, ticker_symbol):
                return None

            def get_timeseries(self, ticker_symbol, start, end):
                return []

        with pytest.raises(TypeError):
            MissingSave()  # type: ignore[abstract]

    def test_incomplete_subclass_raises_type_error_missing_get_latest(self):
        class MissingGetLatest(MetricsRepository):
            def save(self, metrics):
                pass

            def get_timeseries(self, ticker_symbol, start, end):
                return []

        with pytest.raises(TypeError):
            MissingGetLatest()  # type: ignore[abstract]

    def test_incomplete_subclass_raises_type_error_missing_get_timeseries(self):
        class MissingGetTimeseries(MetricsRepository):
            def save(self, metrics):
                pass

            def get_latest(self, ticker_symbol):
                return None

        with pytest.raises(TypeError):
            MissingGetTimeseries()  # type: ignore[abstract]

    def test_concrete_subclass_with_all_methods_instantiates(self):
        class Complete(MetricsRepository):
            def save(self, metrics):
                pass

            def get_latest(self, ticker_symbol):
                return None

            def get_timeseries(self, ticker_symbol, start, end):
                return []

        repo = Complete()
        assert isinstance(repo, MetricsRepository)


# ===========================================================================
# InMemoryMetricsRepository
# ===========================================================================


class TestInMemoryMetricsRepositoryIsSubclass:
    def test_is_subclass_of_metrics_repository(self):
        assert issubclass(InMemoryMetricsRepository, MetricsRepository)

    def test_instance_is_metrics_repository(self):
        repo = InMemoryMetricsRepository()
        assert isinstance(repo, MetricsRepository)


class TestInMemoryMetricsRepositoryInitialState:
    def test_new_instance_starts_empty(self):
        repo = InMemoryMetricsRepository()
        assert repo.get_latest("INFY") is None

    def test_two_instances_do_not_share_state(self):
        """Each InMemoryMetricsRepository has its own isolated store."""
        repo1 = InMemoryMetricsRepository()
        repo2 = InMemoryMetricsRepository()

        repo1.save(make_metrics(ticker="INFY"))

        # Saving to repo1 must not affect repo2
        assert repo2.get_latest("INFY") is None


class TestInMemoryMetricsRepositoryGetLatest:
    @pytest.fixture()
    def repo(self) -> InMemoryMetricsRepository:
        return InMemoryMetricsRepository()

    def test_returns_none_when_empty(self, repo):
        assert repo.get_latest("RELIANCE") is None

    def test_returns_none_for_unknown_ticker(self, repo):
        repo.save(make_metrics(ticker="INFY"))
        assert repo.get_latest("TCS") is None

    def test_returns_saved_metrics(self, repo):
        fm = make_metrics(ticker="INFY")
        repo.save(fm)
        result = repo.get_latest("INFY")
        assert result is fm

    def test_returns_most_recent_when_multiple_saved(self, repo):
        old_ts = MetricTimestamp(datetime(2024, 1, 1, tzinfo=timezone.utc))
        new_ts = MetricTimestamp(datetime(2024, 6, 1, tzinfo=timezone.utc))

        old_fm = make_metrics(ticker="INFY", timestamp=old_ts)
        new_fm = make_metrics(ticker="INFY", timestamp=new_ts)

        repo.save(old_fm)
        repo.save(new_fm)

        result = repo.get_latest("INFY")
        assert result is new_fm

    def test_returns_most_recent_regardless_of_save_order(self, repo):
        """Even if newer is saved first, get_latest returns the highest timestamp."""
        recent_ts = MetricTimestamp(datetime(2024, 6, 15, tzinfo=timezone.utc))
        older_ts = MetricTimestamp(datetime(2024, 5, 1, tzinfo=timezone.utc))

        recent = make_metrics(ticker="TCS", timestamp=recent_ts)
        older = make_metrics(ticker="TCS", timestamp=older_ts)

        # Save newer first
        repo.save(recent)
        repo.save(older)

        assert repo.get_latest("TCS") is recent

    def test_ticker_lookup_is_case_insensitive(self, repo):
        """Repository should normalise the key to uppercase internally."""
        repo.save(make_metrics(ticker="INFY"))
        assert repo.get_latest("infy") is not None
        assert repo.get_latest("INFY") is not None


class TestInMemoryMetricsRepositorySaveAppends:
    """save() must append snapshots; it must never overwrite previous ones."""

    @pytest.fixture()
    def repo(self) -> InMemoryMetricsRepository:
        return InMemoryMetricsRepository()

    def test_all_snapshots_retained_in_timeseries(self, repo):
        ts1 = MetricTimestamp(datetime(2024, 1, 1, tzinfo=timezone.utc))
        ts2 = MetricTimestamp(datetime(2024, 1, 2, tzinfo=timezone.utc))
        ts3 = MetricTimestamp(datetime(2024, 1, 3, tzinfo=timezone.utc))

        fm1 = make_metrics(ticker="SBIN", timestamp=ts1)
        fm2 = make_metrics(ticker="SBIN", timestamp=ts2)
        fm3 = make_metrics(ticker="SBIN", timestamp=ts3)

        repo.save(fm1)
        repo.save(fm2)
        repo.save(fm3)

        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 1, 3, tzinfo=timezone.utc)
        results = repo.get_timeseries("SBIN", start, end)

        assert len(results) == 3
        assert fm1 in results
        assert fm2 in results
        assert fm3 in results

    def test_save_same_metrics_twice_stores_both(self, repo):
        """save() appends; even duplicate saves should not silently deduplicate."""
        fm = make_metrics(ticker="INFY")
        repo.save(fm)
        repo.save(fm)

        start = datetime(2020, 1, 1, tzinfo=timezone.utc)
        end = datetime(2030, 1, 1, tzinfo=timezone.utc)
        results = repo.get_timeseries("INFY", start, end)
        assert len(results) == 2


class TestInMemoryMetricsRepositoryGetTimeseries:
    @pytest.fixture()
    def repo(self) -> InMemoryMetricsRepository:
        return InMemoryMetricsRepository()

    @pytest.fixture()
    def populated_repo(self, repo) -> InMemoryMetricsRepository:
        """Repository pre-loaded with three snapshots on 2024-01-01/02/03."""
        dates = [
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 1, 2, tzinfo=timezone.utc),
            datetime(2024, 1, 3, tzinfo=timezone.utc),
        ]
        for dt in dates:
            repo.save(make_metrics(ticker="HDFC", timestamp=MetricTimestamp(dt)))
        return repo

    def test_returns_empty_list_when_no_data_in_range(self, repo):
        repo.save(
            make_metrics(
                ticker="INFY",
                timestamp=MetricTimestamp(datetime(2024, 6, 1, tzinfo=timezone.utc)),
            )
        )
        start = datetime(2025, 1, 1, tzinfo=timezone.utc)
        end = datetime(2025, 12, 31, tzinfo=timezone.utc)
        assert repo.get_timeseries("INFY", start, end) == []

    def test_returns_empty_list_for_unknown_ticker(self, populated_repo):
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 12, 31, tzinfo=timezone.utc)
        assert populated_repo.get_timeseries("UNKNOWN", start, end) == []

    def test_returns_results_in_ascending_order(self, populated_repo):
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 1, 3, tzinfo=timezone.utc)
        results = populated_repo.get_timeseries("HDFC", start, end)

        timestamps = [r.timestamp.value for r in results]
        assert timestamps == sorted(timestamps)

    def test_honours_inclusive_start_bound(self, populated_repo):
        """snapshot on 2024-01-01 should be included when start == 2024-01-01."""
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 1, 3, tzinfo=timezone.utc)
        results = populated_repo.get_timeseries("HDFC", start, end)
        result_dts = {r.timestamp.value for r in results}
        assert datetime(2024, 1, 1, tzinfo=timezone.utc) in result_dts

    def test_honours_inclusive_end_bound(self, populated_repo):
        """snapshot on 2024-01-03 should be included when end == 2024-01-03."""
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 1, 3, tzinfo=timezone.utc)
        results = populated_repo.get_timeseries("HDFC", start, end)
        result_dts = {r.timestamp.value for r in results}
        assert datetime(2024, 1, 3, tzinfo=timezone.utc) in result_dts

    def test_excludes_snapshots_before_start(self, populated_repo):
        """Only snapshots on/after 2024-01-02 should be returned."""
        start = datetime(2024, 1, 2, tzinfo=timezone.utc)
        end = datetime(2024, 1, 3, tzinfo=timezone.utc)
        results = populated_repo.get_timeseries("HDFC", start, end)
        assert all(r.timestamp.value >= start for r in results)
        result_dts = {r.timestamp.value for r in results}
        assert datetime(2024, 1, 1, tzinfo=timezone.utc) not in result_dts

    def test_excludes_snapshots_after_end(self, populated_repo):
        """Only snapshots up to 2024-01-02 should be returned."""
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 1, 2, tzinfo=timezone.utc)
        results = populated_repo.get_timeseries("HDFC", start, end)
        assert all(r.timestamp.value <= end for r in results)
        result_dts = {r.timestamp.value for r in results}
        assert datetime(2024, 1, 3, tzinfo=timezone.utc) not in result_dts

    def test_narrow_range_returns_single_snapshot(self, populated_repo):
        dt = datetime(2024, 1, 2, tzinfo=timezone.utc)
        results = populated_repo.get_timeseries("HDFC", start=dt, end=dt)
        assert len(results) == 1
        assert results[0].timestamp.value == dt

    def test_different_tickers_do_not_bleed_into_each_other(self, repo):
        ts = MetricTimestamp(datetime(2024, 3, 1, tzinfo=timezone.utc))
        repo.save(make_metrics(ticker="INFY", timestamp=ts))
        repo.save(make_metrics(ticker="TCS", timestamp=ts))

        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 12, 31, tzinfo=timezone.utc)

        infy_results = repo.get_timeseries("INFY", start, end)
        tcs_results = repo.get_timeseries("TCS", start, end)

        assert len(infy_results) == 1
        assert len(tcs_results) == 1
        assert infy_results[0].ticker_symbol == "INFY"
        assert tcs_results[0].ticker_symbol == "TCS"
