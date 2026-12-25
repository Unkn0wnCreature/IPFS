import io
import os
import random

import requests
from fastapi import FastAPI, HTTPException, Query, Response
from PIL import Image, ImageDraw

NODE_URL = os.environ.get('IPFS_NODE_URL', 'http://node1:8000').rstrip('/')

app = FastAPI(title='uploader')


def make_picture(width, height, seed=None):
    if seed is None:
        seed = random.randint(0, 10**9)
    random.seed(seed)

    img = Image.new('RGB', (width, height))
    draw = ImageDraw.Draw(img)

    # градиент между двумя случайными цветами
    c1 = [random.randint(0, 255) for _ in range(3)]
    c2 = [random.randint(0, 255) for _ in range(3)]
    for y in range(height):
        k = y / height
        color = tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color)

    # сверху кидаем случайные кружки
    for _ in range(15):
        r = random.randint(20, min(width, height) // 3)
        x = random.randint(0, width)
        y = random.randint(0, height)
        color = tuple(random.randint(0, 255) for _ in range(3))
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)

    draw.text((10, 10), f'seed = {seed}', fill='white')

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.post('/upload')
def upload_picture(width: int = Query(512, ge=64, le=2048),
                   height: int = Query(512, ge=64, le=2048),
                   seed: int | None = None):
    png = make_picture(width, height, seed)
    filename = f'picture_{width}x{height}.png'
    try:
        r = requests.put(f'{NODE_URL}/files',
                         files={'file': (filename, png, 'image/png')}, timeout=60)
        r.raise_for_status()
    except requests.RequestException as e:
        raise HTTPException(502, f'нода не отвечает: {e}')
    result = r.json()
    result['filename'] = filename
    result['download_url'] = f'{NODE_URL}/files/{result["cid"]}'
    return result


@app.get('/preview')
def preview(width: int = Query(512, ge=64, le=2048),
            height: int = Query(512, ge=64, le=2048),
            seed: int | None = None):
    # просто посмотреть картинку в браузере, без загрузки
    return Response(content=make_picture(width, height, seed), media_type='image/png')