from iqana.modules.dataset.infrastructure.local_file_checker import LocalFileChecker


def test_existing_file_is_found(tmp_path):
    csv = tmp_path / "prices.csv"
    csv.write_text("Timestamp,BTCUSDT\n", encoding="utf-8")

    assert LocalFileChecker().exists(csv) is True


def test_missing_file_is_not_found(tmp_path):
    assert LocalFileChecker().exists(tmp_path / "no_existeix.csv") is False


def test_a_directory_is_not_a_file(tmp_path):
    assert LocalFileChecker().exists(tmp_path) is False
