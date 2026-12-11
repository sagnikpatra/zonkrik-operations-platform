"""Black box integration checks against the running demo; writes portable evidence."""
import json
from pathlib import Path
import urllib.request
import urllib.error
import time
import http.client
from datetime import datetime, timezone

BASE='http://127.0.0.1:8788'
checks=[]
def request(path, body=None, header=True):
    req=urllib.request.Request(BASE+path, data=json.dumps(body).encode() if body is not None else None,
        headers={'Content-Type':'application/json', **({'X-Ops-Demo':'1'} if header else {})})
    try:
        response=urllib.request.urlopen(req,timeout=30)
    except urllib.error.HTTPError as exc:
        response=exc
    return response.code,json.loads(response.read())
def check(name, condition):
    checks.append({'name':name,'passed':bool(condition)})
    if not condition: raise AssertionError(name)

# Bounded readiness wait accommodates a newly created container.
for attempt in range(30):
    try:
        if request('/api/live')[0] == 200:
            break
    except (OSError, http.client.HTTPException):
        pass
    time.sleep(0.5)
else:
    raise RuntimeError('Demo did not become live within 15 seconds')

try:
    check('Mutation without custom header rejected', request('/api/recovery',{},False)[0]==403)
    check('Unknown scenario rejected', request('/api/scenario',{'scenario':'unknown'})[0]==400)
    check('Invalid JSON shape rejected', request('/api/scenario',[])[0]==400)
    for scenario,expected in [('disk-pressure',507),('dependency-timeout',504),('worker-paused',503)]:
        request('/api/scenario',{'scenario':scenario})
        before=request('/api/jobs')[1]
        check(scenario+' rejects work',request('/api/jobs',{})[0]==expected)
        check(scenario+' preserves data',request('/api/jobs')[1]==before)
        check(scenario+' readiness detects degradation',request('/api/ready')[0]==503)
        check(scenario+' liveness stays available',request('/api/live')[0]==200)
    request('/api/scenario',{'scenario':'healthy'})
    check('Healthy readiness restored',request('/api/ready')[0]==200)
    check('Healthy application accepts work',request('/api/jobs',{})[0]==201)
    code,report=request('/api/recovery',{})
    check('Recovery integrity, WAL canary, hashes and application read',code==200 and report['passed'])
    restored=request('/api/recovered-jobs')
    check('Restored database served through HTTP application route',restored[0]==200 and len(restored[1]['jobs'])==report['row_count'])
    check('Unusable recovery target detected before restore',report['damaged_target_detected'])
    child=report['recovered_application']
    check('Separate restored application serves matching data',child['passed'] and child['separate_process'] and child['http_jobs_match'])
    check('Recovered application denies mutations',child['readonly_mutation_denied'])
    check('Recovered application stops after verification',child['child_stopped_after_verification'])
    check('All platform tables recovered',report['all_platform_tables_match'])
    check('Source remains available after recovery',request('/api/ready')[0]==200)
finally:
    request('/api/scenario',{'scenario':'healthy'})
    evidence={'timestamp':datetime.now(timezone.utc).isoformat(),'checks':checks,'recovery':locals().get('report'),
              'scope':'Isolated demo. These checks do not certify production recovery.'}
    Path('evidence').mkdir(exist_ok=True)
    Path('evidence/latest-verification.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
print(f'PASS: {len(checks)} integration checks. Evidence: evidence/latest-verification.json')
