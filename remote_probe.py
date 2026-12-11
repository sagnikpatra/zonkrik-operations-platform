"""Read-only, bounded probe executed over SSH. Never collects documents or secrets."""
import concurrent.futures
import json
import os
import shutil
import subprocess
import time
import urllib.request
PEER_CONFIG = None

TARGETS = [
    ('immich', 'Immich API ping', 'http://127.0.0.1:2284/api/server/ping', 'pong'),
    ('n8n', 'n8n readiness', 'http://127.0.0.1:5678/healthz/readiness', None),
    ('navidrome', 'Navidrome ping', 'http://127.0.0.1:4533/ping', None),
]

def probe(target):
    ident, label, url, expected = target
    started = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=4) as response:
            body = response.read(4096).decode('utf-8', errors='replace')
            passed = response.status == 200 and (expected is None or expected in body)
            detail = 'HTTP 200 health response' if passed else 'Unexpected health response'
        state = 'healthy' if passed else 'unhealthy'
    except Exception as exc:
        state, detail = 'unhealthy', 'Health probe failed: ' + type(exc).__name__
    return {'id': ident, 'label': label, 'state': state, 'detail': detail,
            'latency_ms': round((time.monotonic() - started) * 1000, 2),
            'scope': 'live', 'coverage': 'Health endpoint only; no signed-in workflow'}

def peer_probe():
    started=time.monotonic()
    script="import json,socket,shutil,os;d=shutil.disk_usage('/');print(json.dumps({'host':socket.gethostname(),'free_bytes':d.free,'total_bytes':d.total,'load_average':os.getloadavg()}))"
    if not PEER_CONFIG:
        return {'id':'homeserveer-host','label':'Homeserveer host telemetry','scope':'live','state':'unknown',
                'detail':'Peer monitoring not configured','coverage':'No peer probe configured'}
    command=['ssh','-T','-i',PEER_CONFIG['identity'],'-o','BatchMode=yes',
             '-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','HostKeyAlias='+PEER_CONFIG['host_key_alias'],
             '-o','ConnectTimeout=4','-o','ServerAliveInterval=2','-o','ServerAliveCountMax=2',
             PEER_CONFIG['destination'],'timeout 5s python3 -u -']
    service={'id':'homeserveer-host','label':'Homeserveer host telemetry','scope':'live',
             'coverage':'SSH host identity and root free space; no application workflow'}
    try:
        response=subprocess.run(command,input=script,text=True,capture_output=True,timeout=9)
        data=json.loads(response.stdout)
        if response.returncode or data['host']!='homeserveer':raise ValueError('Host probe failed')
        service.update(state='healthy',detail='Verified Homeserveer identity over trusted SSH hop',
                       free_bytes=data['free_bytes'],total_bytes=data['total_bytes'],load_average=data['load_average'])
    except Exception as exc:
        service.update(state='unhealthy',detail='Homeserveer probe unavailable: '+type(exc).__name__)
    service['latency_ms']=round((time.monotonic()-started)*1000,2)
    return service

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    peer=pool.submit(peer_probe)
    services = list(pool.map(probe, TARGETS))
    services.append(peer.result())
unit = subprocess.run(['systemctl', 'is-active', 'zonkrik-music.service'], capture_output=True, text=True, timeout=4)
services.append({'id': 'superapp-process', 'label': 'Superapp systemd process',
    'state': 'healthy' if unit.stdout.strip() == 'active' else 'unhealthy',
    'detail': 'systemd ' + unit.stdout.strip(), 'scope': 'live', 'coverage': 'Process state only; not application readiness'})
disk = shutil.disk_usage('/')
services.append({'id':'root-reserve','label':'Lenovo root storage reserve',
    'state':'healthy' if disk.free >= 100 * 1024**3 else 'unhealthy',
    'detail': '100 GiB reserve threshold', 'free_bytes':disk.free,'total_bytes':disk.total,
    'scope':'live','coverage':'Root filesystem free space only'})
print(json.dumps({'captured_at':time.time(),'source':'Zonkrik Lenovo via SSH','services':services,
                  'host':{'root_free_bytes':disk.free,'load_average':list(os.getloadavg())}}))
