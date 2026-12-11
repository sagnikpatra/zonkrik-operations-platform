"""Observe scheduled collection and API ingestion without triggering extra probes."""
import argparse
import json
from pathlib import Path
import time
import urllib.request
import os
from datetime import datetime,timezone

parser=argparse.ArgumentParser()
parser.add_argument('--samples',type=int,default=6)
parser.add_argument('--timeout',type=int,default=480)
args=parser.parse_args()
started=time.monotonic()
BASE=os.environ.get('OPS_VERIFY_BASE','http://127.0.0.1:8788').rstrip('/')
samples=[]
seen=set()
errors=[]

while len(samples)<args.samples and time.monotonic()-started<args.timeout:
    try:
        with urllib.request.urlopen(BASE+'/api/status',timeout=5) as response:
            status=json.loads(response.read())
        monitor=status['monitor']
        capture=monitor.get('captured_at')
        if capture and capture not in seen:
            seen.add(capture)
            with urllib.request.urlopen(BASE+'/api/incidents',timeout=5) as response:
                incidents=json.loads(response.read())['incidents']
            states={s['id']:s['state'] for s in monitor['services']}
            sample={'observed_at':datetime.now(timezone.utc).isoformat(),'captured_at':capture,
                    'fresh':monitor['fresh'],'age_seconds':round(time.time()-capture,2),
                    'transport':monitor.get('transport'), 'states':states,
                    'collector_incident_resolved':not any(i['service']=='collector' and i['scope']=='live' and i['resolved_at'] is None for i in incidents)}
            sample['passed']=(sample['fresh'] and bool(sample['transport'] and sample['transport']['successful'])
                and {'immich','n8n','navidrome','superapp-process','root-reserve','homeserveer-host'}<=states.keys()
                and all(s!='unknown' for s in states.values()) and sample['collector_incident_resolved'])
            samples.append(sample)
            print(json.dumps({'sample':len(samples),**sample}),flush=True)
    except Exception as exc:
        errors.append({'time':datetime.now(timezone.utc).isoformat(),'error':type(exc).__name__})
    if len(samples)<args.samples:time.sleep(5)

gaps=[round(b['captured_at']-a['captured_at'],2) for a,b in zip(samples,samples[1:])]
report={'started_at':samples[0]['observed_at'] if samples else None,
        'completed_at':datetime.now(timezone.utc).isoformat(),'requested_samples':args.samples,'samples':samples,
        'capture_gaps_seconds':gaps,'api_errors':errors,
        'passed':len(samples)==args.samples and all(s['passed'] for s in samples) and not errors and all(0<gap<=90 for gap in gaps),
        'scope':'Bounded observation of scheduled collection. Healthy transport does not imply all monitored applications are healthy.'}
Path('evidence').mkdir(exist_ok=True)
Path('evidence/continuity-verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('PASS: scheduled monitoring continuity' if report['passed'] else 'FAIL: see evidence/continuity-verification.json',flush=True)
raise SystemExit(0 if report['passed'] else 1)
