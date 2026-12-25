from ipfs import split_file


def test_roundtrip():
    data = bytes(range(256)) * 10  # 2560 байт
    chunks = split_file(data, 100)
    assert b''.join(chunks) == data
    assert len(chunks) == 26
    assert len(chunks[-1]) == 60


def test_empty():
    assert split_file(b'', 100) == []


def test_smaller_than_chunk():
    assert split_file(b'abc', 100) == [b'abc']


def test_exact_multiple():
    assert len(split_file(b'x' * 200, 100)) == 2  # без пустого хвоста