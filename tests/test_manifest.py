import pytest

from ipfs import assemble_file, build_manifest, get_cid, get_manifest_cid, split_file


def make(data):
    chunks = split_file(data, 16)
    m = build_manifest(chunks, 'test.bin', 'application/octet-stream', chunk_size=16)
    blocks = {get_cid(c): c for c in chunks}
    return m, blocks


def test_build_and_assemble():
    data = b'a' * 50
    m, blocks = make(data)
    assert assemble_file(m, blocks) == data
    assert m['size'] == 50
    assert len(m['chunks']) == 4


def test_empty_file():
    m, blocks = make(b'')
    assert assemble_file(m, blocks) == b''


def test_broken_block():
    m, blocks = make(b'a' * 32)
    blocks[m['chunks'][0]['cid']] = b'x' * 16  # подменили содержимое
    with pytest.raises(ValueError):
        assemble_file(m, blocks)


def test_missing_block():
    m, blocks = make(b'a' * 32)
    del blocks[m['chunks'][0]['cid']]
    with pytest.raises(ValueError):
        assemble_file(m, blocks)


def test_manifest_cid_stable():
    # порядок ключей в dict не должен влиять на cid
    m, _ = make(b'hello')
    m2 = dict(reversed(list(m.items())))
    assert get_manifest_cid(m) == get_manifest_cid(m2)


def test_chunk_order_matters():
    m1, _ = make(b'a' * 16 + b'b' * 16)
    m2, _ = make(b'b' * 16 + b'a' * 16)
    assert get_manifest_cid(m1) != get_manifest_cid(m2)