import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from iqana.modules.step.domain.evidence import Measurement
from iqana.modules.step.infrastructure.metrics.metric_calculator import MetricCalculatorAdapter
from iqana.modules.step.infrastructure.metrics.metric_strategies import MetricStrategyFactory
from iqana.shared.ports.sources import Source


class MetricCalculatorTest(unittest.IsolatedAsyncioTestCase):
    def test_factory_supports_operations_and_rejects_unknown(self):
        import pandas as pd
        values = pd.Series([1.0, 3.0], index=pd.to_datetime(["2024-01-01", "2024-01-02"]))
        factory = MetricStrategyFactory()
        self.assertEqual(factory.for_operation("mean").calculate(values).value, 2)
        self.assertEqual(factory.for_operation("change_pct").calculate(values).value, 200)
        with self.assertRaisesRegex(ValueError, "Unknown operation"):
            factory.for_operation("median")

    async def test_calculator_returns_exact_windows_and_handles_conflicting_duplicates(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "data").mkdir()
            (folder / "data" / "btc_glassnode_test.csv").write_text(
                "timestamp,x\n01/01/24 00:00,1\n01/02/24 00:00,2\n"
                "01/02/24 00:00,4\n01/03/24 00:00,3\n", encoding="utf-8")
            source = Source("btc_glassnode_test.csv", "daily", "test", ("x",),
                            date(2024, 1, 1), date(2024, 1, 3),
                            {"x": (date(2024, 1, 1), date(2024, 1, 3))})
            rows = await MetricCalculatorAdapter(folder).measure(
                source, [Measurement(column="x", operation="mean")],
                date(2024, 1, 1), date(2024, 1, 3))
            annual = next(row for row in rows if row["window"] == "2024")
            self.assertEqual(annual["value"], 8 / 3)
            self.assertEqual(annual["valid_days"], 3)
            self.assertEqual(annual["duplicate_sensitivity"]["first_row_result"], 2)
            self.assertEqual(annual["duplicate_sensitivity"]["conflicting_duplicate_timestamps"], 1)

    async def test_hourly_volume_is_daily_sum_only_for_complete_days(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "data").mkdir()
            lines = ["Timestamp,amount"] + [f"2024-01-01 {hour:02d}:00:00,{hour + 1}" for hour in range(24)]
            (folder / "data" / "binance_futures_quote_asset_volume_fixture.csv").write_text(
                "\n".join(lines), encoding="utf-8")
            source = Source("binance_futures_quote_asset_volume_fixture.csv", "volume", "test",
                            ("amount",), date(2024, 1, 1), date(2024, 1, 1),
                            {"amount": (date(2024, 1, 1), date(2024, 1, 1))})
            rows = await MetricCalculatorAdapter(folder).measure(
                source, [Measurement(column="amount", operation="sum")],
                date(2024, 1, 1), date(2024, 1, 1))
            row = next(item for item in rows if item["window"] == "period")
            self.assertEqual(row["value"], sum(range(1, 25)))
            self.assertEqual(row["temporal_basis"]["reported_resolution"], "1d")

