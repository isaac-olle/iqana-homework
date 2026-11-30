from pathlib import Path

from iqana.modules.dataset.domain.dataset import Dataset


def test_dataset_name_is_the_file_name_without_extension():
    assert Dataset(path=Path("data/btc_glassnode_metrics.csv")).name == "btc_glassnode_metrics"


def test_datasets_with_the_same_path_are_equal():
    assert Dataset(path=Path("a.csv")) == Dataset(path=Path("a.csv"))
    assert Dataset(path=Path("a.csv")) != Dataset(path=Path("b.csv"))
