import hashlib

from ipfs import get_cid


def test_matches_sha256():
    assert get_cid(b'hello') == hashlib.sha256(b'hello').hexdigest()


def test_same_data_same_cid():
    assert get_cid(b'abc') == get_cid(b'abc')


def test_one_byte_changes_cid():
    assert get_cid(b'hello world') != get_cid(b'hello worlds')


def test_empty():
    assert get_cid(b'') == hashlib.sha256(b'').hexdigest()