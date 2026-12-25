import os
import subprocess
import time

import pytest
import requests

NODE1 = 'http://localhost:8001'
NODE2 = 'http://localhost:8002'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def compose(*args):
    subprocess.run(['docker', 'compose', *args], cwd=ROOT, check=True)


def node_alive(url):
    try:
        return requests.get(url + '/health', timeout=2).status_code == 200
    except requests.RequestException:
        return False


def wait_up(url, timeout=60):
    for _ in range(timeout):
        if node_alive(url):
            return
        time.sleep(1)
    raise RuntimeError(url + ' так и не поднялась')


def test_replication():
    if not (node_alive(NODE1) and node_alive(NODE2)):
        pytest.skip('сначала подними стек: docker compose up -d --build')

    # сценарий из задания: грузим на ноду 1, гасим её, качаем с ноды 2
    original = os.urandom(600 * 1024)  # заведомо больше двух чанков
    r = requests.put(NODE1 + '/files', files={'file': ('random.bin', original)}, timeout=60)
    assert r.status_code == 200
    cid = r.json()['cid']

    try:
        compose('stop', 'node1')
        time.sleep(2)
        r = requests.get(f'{NODE2}/files/{cid}', timeout=60)
        assert r.status_code == 200
        assert r.content == original  # байт в байт
    finally:
        compose('start', 'node1')
        wait_up(NODE1)

    # заодно проверяем, что данные пережили перезапуск контейнера
    compose('restart', 'node1')
    wait_up(NODE1)
    r = requests.get(f'{NODE1}/files/{cid}', timeout=60)
    assert r.content == original