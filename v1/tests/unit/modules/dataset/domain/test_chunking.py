import pytest

from iqana.modules.dataset.domain.chunking import chunk


def test_empty_series_has_no_chunks():
    assert chunk([], size=5, overlap=1) == []


def test_series_shorter_than_a_chunk_is_a_single_chunk():
    assert chunk([1, 2, 3], size=5, overlap=1) == [[1, 2, 3]]


def test_chunks_overlap_and_cover_the_whole_series():
    assert chunk(list(range(10)), size=4, overlap=1) == [[0, 1, 2, 3], [3, 4, 5, 6], [6, 7, 8, 9]]


def test_last_chunk_can_be_shorter():
    assert chunk(list(range(9)), size=4, overlap=1) == [[0, 1, 2, 3], [3, 4, 5, 6], [6, 7, 8]]


def test_exact_fit_has_no_extra_chunk():
    assert chunk(list(range(4)), size=4, overlap=1) == [[0, 1, 2, 3]]


def test_every_item_appears_in_some_chunk():
    items = list(range(2208))
    chunks = chunk(items, size=300, overlap=30)

    assert {i for c in chunks for i in c} == set(items)
    assert len(chunks) == 9


@pytest.mark.parametrize("size, overlap", [(0, 0), (-1, 0), (3, 3), (3, -1)])
def test_invalid_parameters_are_rejected(size, overlap):
    with pytest.raises(ValueError):
        chunk([1, 2, 3], size=size, overlap=overlap)
