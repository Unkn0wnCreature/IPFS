import hashlib
import json
import os
import re

CHUNK_SIZE = int(os.environ.get('CHUNK_SIZE', 256 * 1024))
DATA_DIR = os.environ.get('DATA_DIR', 'data')
BLOCKS_DIR = os.path.join(DATA_DIR, 'blocks')
MANIFESTS_DIR = os.path.join(DATA_DIR, 'manifests')


def get_cid(data):
    # в настоящем IPFS там multihash и куча всего, у нас просто sha256
    return hashlib.sha256(data).hexdigest()


def split_file(data, chunk_size=CHUNK_SIZE):
    # последний кусок может быть короче, пустой файл -> пустой список
    return [data[i:i + chunk_size] for i in range(0, len(data), chunk_size)]


def build_manifest(chunks, filename, content_type, chunk_size=CHUNK_SIZE):
    return {
        'filename': filename,
        'content_type': content_type,
        'size': sum(len(c) for c in chunks),
        'chunk_size': chunk_size,
        'chunks': [{'cid': get_cid(c), 'size': len(c)} for c in chunks],
    }


def manifest_bytes(manifest):
    # ключи сортируем, иначе один и тот же манифест будет сериализоваться
    # по-разному и cid начнёт прыгать
    return json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode('utf-8')


def get_manifest_cid(manifest):
    return get_cid(manifest_bytes(manifest))


def assemble_file(manifest, blocks):
    data = b''
    for chunk in manifest['chunks']:
        cid = chunk['cid']
        if cid not in blocks:
            raise ValueError('нет блока ' + cid)
        if get_cid(blocks[cid]) != cid:
            raise ValueError('блок не совпадает со своим cid: ' + cid)
        data += blocks[cid]
    if len(data) != manifest['size']:
        raise ValueError('итоговый размер не сошёлся с манифестом')
    return data


def save_block(cid, data):
    os.makedirs(BLOCKS_DIR, exist_ok=True)
    with open(os.path.join(BLOCKS_DIR, cid), 'wb') as f:
        f.write(data)


def load_block(cid):
    # cid прилетает из url, проверяем что это хэш, а не путь вида ../../etc/passwd
    if not re.fullmatch(r'[0-9a-f]{64}', cid):
        return None
    path = os.path.join(BLOCKS_DIR, cid)
    if not os.path.exists(path):
        return None
    with open(path, 'rb') as f:
        return f.read()


def save_manifest(cid, manifest):
    os.makedirs(MANIFESTS_DIR, exist_ok=True)
    with open(os.path.join(MANIFESTS_DIR, cid + '.json'), 'wb') as f:
        f.write(manifest_bytes(manifest))


def load_manifest(cid):
    if not re.fullmatch(r'[0-9a-f]{64}', cid):
        return None
    path = os.path.join(MANIFESTS_DIR, cid + '.json')
    if not os.path.exists(path):
        return None
    with open(path, 'rb') as f:
        return json.load(f)