from datetime import date

import pytest

from iqana.modules.dataset.domain.errors import DatasetFormatError
from iqana.modules.dataset.infrastructure.csv_candle_loader import CsvCandleLoader


def write(tmp_path, text):
    path = tmp_path / "f.csv"
    path.write_text(text)
    return path


def test_resamples_hourly_closes_to_the_last_close_of_each_day(tmp_path):
    path = write(
        tmp_path,
        "Timestamp,BTCUSDT,ETHUSDT\n"
        "2020-01-01 00:00:00,100,1\n"
        "2020-01-01 23:00:00,110,2\n"
        "2020-01-02 00:00:00,120,3\n",
    )

    candles = CsvCandleLoader().load(path)

    assert [(c.day, c.close) for c in candles] == [(date(2020, 1, 1), 110.0), (date(2020, 1, 2), 120.0)]


def test_empty_cells_are_ignored_and_empty_days_dropped(tmp_path):
    path = write(
        tmp_path,
        "Timestamp,BTCUSDT\n2020-01-01 00:00:00,\n2020-01-02 00:00:00,5\n2020-01-04 00:00:00,7\n",
    )

    assert [c.day for c in CsvCandleLoader().load(path)] == [date(2020, 1, 2), date(2020, 1, 4)]


def test_missing_column_is_a_format_error(tmp_path):
    path = write(tmp_path, "Timestamp,ETHUSDT\n2020-01-01 00:00:00,1\n")

    with pytest.raises(DatasetFormatError):
        CsvCandleLoader().load(path)


def test_bad_date_format_is_a_format_error(tmp_path):
    path = write(tmp_path, "Timestamp,BTCUSDT\n1/1/20 0:00,1\n")

    with pytest.raises(DatasetFormatError):
        CsvCandleLoader().load(path)
