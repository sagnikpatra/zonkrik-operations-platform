"""Exercise actual container restart with an acknowledged open lab incident."""
import json
from pathlib import Path
import subprocess
import time
import urllib.request
from datetime import datetime,timezone

def call(route,body=None):
    req=urllib.request.Request('http://127.0.0.1:8788'+route,data=json.dumps(body).encode() if body is not None else None,
                              headers={'X-Ops-Demo':'1','Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=20) as response:return json.loads(response.read())

call('/api/scenario',{'scenario':'healthy'})
call('/api/scenario',{'scenario':'worker-paused'})
incident=next(i for i in call('/api/incidents')['incidents'] if i['scope']=='lab' and i['resolved_at'] is None)
call('/api/incidents/ack',{'id':incident['id']})
before=call('/api/status')
subprocess.run(['docker','compose','restart','operations'],check=True,timeout=35)
for _ in range(40):
    try:
        call('/api/live');break
    except Exception:time.sleep(.5)
else:raise RuntimeError('Restart failed')
after=call('/api/status')
saved=next(i for i in call('/api/incidents')['incidents'] if i['id']==incident['id'])
checks={'open_incident_survives':saved['resolved_at'] is None,
        'acknowledgment_survives':saved['acknowledged_at'] is not None,
        'scenario_survives':after['scenario']=='worker-paused',
        'audit_survives':any(e['action']=='Incident acknowledged' for e in after['events']),
        'receipt_survives':before['recovery']['run_id']==after['recovery']['run_id'],
        'jobs_survive':before['database_rows']==after['database_rows']}
call('/api/scenario',{'scenario':'healthy'})
resolved=next(i for i in call('/api/incidents')['incidents'] if i['id']==incident['id'])
checks['incident_resolves_after_recovery']=resolved['resolved_at'] is not None
report={'timestamp':datetime.now(timezone.utc).isoformat(),'checks':checks,'passed':all(checks.values()),'incident_id':incident['id']}
Path('evidence/restart-verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
assert report['passed'],report
print('PASS: 7 actual container restart/persistence checks')
