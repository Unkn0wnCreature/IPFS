import os

import requests
from fastapi import Body, FastAPI, File, HTTPException, Request, Response, UploadFile

import ipfs

PEER = os.environ.get('IPFS_PEER', '').rstrip('/')
TIMEOUT = 5  # без таймаута при мёртвом напарнике всё будет висеть

app = FastAPI(title='ipfs-node')


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.put('/files')
def upload_file(file: UploadFile = File(...)):
    data = file.file.read()
    chunks = ipfs.split_file(data)

    blocks = {}
    for chunk in chunks:
        cid = ipfs.get_cid(chunk)
        ipfs.save_block(cid, chunk)  # одинаковые куски перезапишут сами себя, и ладно
        blocks[cid] = chunk

    manifest = ipfs.build_manifest(chunks, file.filename or 'file.bin',
                                   file.content_type or 'application/octet-stream')
    cid = ipfs.get_manifest_cid(manifest)
    ipfs.save_manifest(cid, manifest)

    replicated = push_to_peer(cid, manifest, blocks)
    return {'cid': cid, 'size': len(data), 'chunks': len(chunks), 'replicated': replicated}


@app.get('/files/{cid}')
def download_file(cid: str):
    manifest = get_manifest_or_404(cid)
    blocks = {}
    for chunk in manifest['chunks']:
        blocks[chunk['cid']] = get_block_or_404(chunk['cid'])
    try:
        data = ipfs.assemble_file(manifest, blocks)
    except ValueError as e:
        raise HTTPException(502, str(e))
    filename = manifest['filename']
    return Response(content=data, media_type=manifest['content_type'],
                    headers={'Content-Disposition': f'attachment; filename="{filename}"'})


@app.get('/manifests/{cid}')
def get_manifest(cid: str):
    return get_manifest_or_404(cid)


@app.get('/blocks/{cid}')
def get_block(cid: str):
    return Response(content=get_block_or_404(cid), media_type='application/octet-stream')


# ручки ниже нужны только для репликации между нодами

@app.put('/blocks/{cid}')
async def put_block(cid: str, request: Request):
    data = await request.body()
    if ipfs.get_cid(data) != cid:
        raise HTTPException(400, 'cid не совпадает с содержимым')
    ipfs.save_block(cid, data)
    return {'ok': True}


@app.put('/manifests/{cid}')
def put_manifest(cid: str, manifest: dict = Body(...)):
    if ipfs.get_manifest_cid(manifest) != cid:
        raise HTTPException(400, 'cid не совпадает с манифестом')
    ipfs.save_manifest(cid, manifest)
    return {'ok': True}


def push_to_peer(cid, manifest, blocks):
    # отправляем копию напарнику сразу при загрузке. если он лежит - не страшно,
    # при скачивании он сам подтянет недостающие блоки (см. get_block_or_404)
    if not PEER:
        return False
    try:
        r = requests.put(f'{PEER}/manifests/{cid}', json=manifest, timeout=TIMEOUT)
        r.raise_for_status()
        for block_cid, data in blocks.items():
            r = requests.put(f'{PEER}/blocks/{block_cid}', data=data, timeout=TIMEOUT)
            r.raise_for_status()
        return True
    except requests.RequestException:
        print('напарник недоступен, репликация произойдёт при скачивании')
        return False


def get_manifest_or_404(cid):
    manifest = ipfs.load_manifest(cid)
    if manifest is None and PEER:
        try:
            r = requests.get(f'{PEER}/manifests/{cid}', timeout=TIMEOUT)
            if r.status_code == 200 and ipfs.get_manifest_cid(r.json()) == cid:
                manifest = r.json()
                ipfs.save_manifest(cid, manifest)
        except requests.RequestException:
            pass
    if manifest is None:
        raise HTTPException(404, 'манифест не найден')
    return manifest


def get_block_or_404(cid):
    block = ipfs.load_block(cid)
    if block is None and PEER:
        try:
            r = requests.get(f'{PEER}/blocks/{cid}', timeout=TIMEOUT)
            # чужие данные проверяем по хэшу, мало ли что напарник прислал
            if r.status_code == 200 and ipfs.get_cid(r.content) == cid:
                block = r.content
                ipfs.save_block(cid, block)  # кэшируем у себя
        except requests.RequestException:
            pass
    if block is None:
        raise HTTPException(404, 'блок не найден')
    return block