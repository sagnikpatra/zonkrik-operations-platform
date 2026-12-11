"""Zonkrik operations: read-only telemetry, persistent incidents and recovery."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import threading
import time
import uuid
import subprocess
import sys
import urllib.request
import store
import socket
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('OPS_DATA', ROOT / 'runtime'))
RECOVERY = os.environ.get('OPS_RECOVERY') == '1'
DATABASE = Path(os.environ.get('OPS_DATABASE', DATA / 'service.db'))
MONITOR = Path(os.environ.get('OPS_MONITOR', '/monitor/status.json' if Path('/monitor').exists() else DATA / 'monitor/status.json'))
MONITOR_STATE = {'fresh':False,'services':[]}
LOCK = threading.RLock()
FAULTS = {'healthy', 'disk-pressure', 'dependency-timeout', 'worker-paused'}
STATE = {'scenario': 'healthy', 'events': [], 'recovery': None, 'requests': 0}

def now():
    return datetime.now(timezone.utc).isoformat()

def connect(path=None):
    target = Path(path or DATABASE)
    if RECOVERY:
        return sqlite3.connect(target.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)
    return sqlite3.connect(target, timeout=5)

def init():
    DATA.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, name TEXT, status TEXT)')
        store.initialize(db)
        if db.execute('SELECT count(*) FROM jobs').fetchone()[0] == 0:
            db.executemany('INSERT INTO jobs(name,status) VALUES (?,?)', [(f'sample-job-{i}', 'complete') for i in range(1, 38)])
        setting = db.execute("SELECT value FROM settings WHERE key='scenario'").fetchone()
        STATE['scenario'] = setting[0] if setting and setting[0] in FAULTS else 'healthy'

def rows(path=None):
    with connect(path) as db:
        return db.execute('SELECT id,name,status FROM jobs ORDER BY id').fetchall()

def logical_hash(values):
    return hashlib.sha256(json.dumps(values, separators=(',', ':')).encode()).hexdigest()

def event(action, detail):
    with connect() as db:
        store.audit(db,action,detail)

def persisted():
    with connect() as db:
        db.row_factory = sqlite3.Row
        events = [{'time':datetime.fromtimestamp(r['time'],timezone.utc).isoformat(),
                   'action':r['action'],'detail':r['detail']} for r in db.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 30')]
        receipt = db.execute('SELECT report FROM receipts ORDER BY time DESC LIMIT 1').fetchone()
    return events, json.loads(receipt[0]) if receipt else None

def monitor_once():
    global MONITOR_STATE
    try:
        report = json.loads(MONITOR.read_text(encoding='utf-8'))
        if not isinstance(report,dict):
            raise ValueError('Invalid collector report')
    except (OSError, ValueError):
        report = {'services':[], 'error':'Collector report unavailable'}
    with LOCK, connect() as db:
        MONITOR_STATE = store.ingest(db,report)

def monitor_loop():
    global MONITOR_STATE
    while True:
        try:
            monitor_once()
        except Exception as exc:
            print('Monitor ingestion failed: '+type(exc).__name__, flush=True)
            with LOCK, connect() as db:
                MONITOR_STATE = store.ingest(db,{'services':[],'error':'Invalid collector data'})
        time.sleep(10)

def jobs(path=None):
    return {'jobs': rows(path)}

def status():
    scenario = STATE['scenario']
    free = shutil.disk_usage(DATA).free
    events, recovery = persisted()
    return {**STATE, 'events':events,'recovery':recovery,'monitor':MONITOR_STATE,
            'instance':{'pid':os.getpid(),'recovery_readonly':RECOVERY},
            'time': now(), 'mode': 'recovered read-only snapshot' if RECOVERY else 'live monitoring with isolated recovery lab', 'database_rows': len(rows()),
            'disk_free_bytes': free, 'healthy': scenario == 'healthy',
            'diagnosis': {
                'healthy': 'Service ready. No injected fault.',
                'disk-pressure': 'Simulated reserve gate blocks new jobs. No disk is filled.',
                'dependency-timeout': 'Simulated upstream timeout returns 504. No external request is sent.',
                'worker-paused': 'Simulated worker pause returns 503. Existing records remain available.'
            }[scenario]}

TABLES = ('jobs','audit','checks','incidents','receipts','settings')
def dataset(path=None):
    with connect(path) as db:
        return {table:db.execute('SELECT * FROM '+table+' ORDER BY rowid').fetchall() for table in TABLES}

def start_recovered(target, restored, expected):
    """Launch a fresh interpreter with a read-only recovered database; always stop it."""
    ready = target / 'child-ready.json'
    env = {**os.environ,'OPS_RECOVERY':'1','OPS_DATABASE':str(restored),
           'OPS_BIND':'127.0.0.1','OPS_PORT':'0','OPS_CHILD_READY':str(ready)}
    with (target/'child.log').open('w',encoding='utf-8') as log:
        process = subprocess.Popen([sys.executable,str(ROOT/'app.py')],env=env,stdout=log,stderr=log)
        result = {}
        try:
            deadline = time.monotonic()+10
            while not ready.exists():
                if process.poll() is not None or time.monotonic()>deadline:
                    raise RuntimeError('Recovered application failed to start')
                time.sleep(.05)
            endpoint = json.loads(ready.read_text())
            base = 'http://127.0.0.1:'+str(endpoint['port'])
            def get(route):
                with urllib.request.urlopen(base+route,timeout=3) as response:
                    return json.loads(response.read())
            live = get('/api/live')
            restored_jobs = get('/api/jobs')['jobs']
            restored_status = get('/api/status')
            restored_incidents = get('/api/incidents')['incidents']
            passed = (endpoint['pid'] == process.pid and process.pid != os.getpid()
                      and live['alive'] and restored_status['instance']['recovery_readonly']
                      and logical_hash(restored_jobs)==logical_hash(expected['jobs'])
                      and logical_hash([list(row.values()) for row in restored_incidents]) == logical_hash(list(reversed(expected['incidents']))[:100]))
            # A recovered application must not accept writes.
            request = urllib.request.Request(base+'/api/jobs',data=b'{}',headers={'X-Ops-Demo':'1'})
            try:
                urllib.request.urlopen(request,timeout=3)
                readonly = False
            except urllib.error.HTTPError as exc:
                readonly = exc.code == 403
            result.update({'passed':bool(passed and readonly),'child_pid':process.pid,
                    'parent_pid':os.getpid(),'http_jobs_match':logical_hash(restored_jobs)==logical_hash(expected['jobs']),
                    'http_incident_count':len(restored_incidents),'readonly_mutation_denied':readonly,
                    'separate_process':process.pid!=os.getpid()})
            return result
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
            result['child_stopped_after_verification'] = process.poll() is not None

def drill():
    """Restore to a unique target, verify before exposing it; never replace live DB."""
    started = time.perf_counter()
    run_id = str(uuid.uuid4())
    target = DATA / 'drills' / run_id
    target.mkdir(parents=True)
    backup = target / 'snapshot.db'
    restored = target / 'restored.db'
    # Keep a live WAL writer connection open during snapshot creation.
    with connect() as source:
        source.execute('PRAGMA wal_autocheckpoint=0')
        source.execute('INSERT INTO jobs(name,status) VALUES (?,?)', ('recovery-canary-' + run_id, 'complete'))
        source.commit()
        expected = rows()
        expected_dataset = dataset()
        with sqlite3.connect(backup) as dest:
            source.backup(dest)
        backup_hash = hashlib.sha256(backup.read_bytes()).hexdigest()
        restored.write_bytes(b'simulated unusable database')
        try:
            with connect(restored) as damaged:
                damaged.execute('PRAGMA integrity_check').fetchone()
            corruption_detected = False
        except sqlite3.DatabaseError:
            corruption_detected = True
        shutil.copyfile(backup, restored)
        copy_hash = hashlib.sha256(restored.read_bytes()).hexdigest()
        with connect(restored) as check:
            integrity = check.execute('PRAGMA integrity_check').fetchone()[0]
        actual = jobs(restored)['jobs']
        all_tables_match = expected_dataset == dataset(restored)
        child = start_recovered(target,restored,expected_dataset)
        canary = any(row[1] == 'recovery-canary-' + run_id for row in actual)
        passed = corruption_detected and integrity == 'ok' and expected == actual and canary and backup_hash == copy_hash and all_tables_match and child['passed']
        report = {'run_id': run_id, 'timestamp': now(), 'passed': passed,
                  'integrity_check': integrity, 'row_count': len(actual), 'damaged_target_detected': corruption_detected,
                  'logical_sha256': logical_hash(actual), 'snapshot_sha256': backup_hash,
                  'restored_file_sha256': copy_hash, 'rows_match': expected == actual,
                  'committed_wal_canary_found': canary,
                  'source_unchanged_by_restore': expected == rows(),
                  'application_read_verified': actual == expected,
                  'all_platform_tables_match':all_tables_match,
                  'recovered_application':child,
                  'duration_seconds': round(time.perf_counter() - started, 4),
                  'scope': 'Platform database including real telemetry and incident history restored into a separate read-only application process; not production workload disaster recovery.'}
    report['passed'] = report['passed'] and report['source_unchanged_by_restore']
    (target / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    STATE['recovery'] = report
    with connect() as db:
        db.execute('INSERT INTO receipts VALUES (?,?,?)',(run_id,time.time(),json.dumps(report)))
    event('Recovery drill', 'Passed' if report['passed'] else 'Failed')
    return report

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def respond(self, code, value, kind='application/json'):
        body = json.dumps(value).encode() if kind == 'application/json' else value
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        # Process liveness must not wait behind a database/recovery request.
        if self.path == '/api/live':
            return self.respond(200, {'alive': True})
        with LOCK:
            STATE['requests'] += 1
            if self.path == '/api/live':
                return self.respond(200, {'alive': True})
            if self.path == '/api/incidents':
                with connect() as db:
                    return self.respond(200,{'incidents':store.incidents(db)})
            if self.path == '/api/history':
                with connect() as db:
                    return self.respond(200,{'checks':store.history(db)})
            if self.path == '/api/ready':
                return self.respond(200 if STATE['scenario'] == 'healthy' else 503, status())
            if self.path == '/api/status':
                return self.respond(200, status())
            if self.path == '/api/jobs':
                return self.respond(200, jobs())
            if self.path == '/api/recovered-jobs':
                if not STATE['recovery'] or not STATE['recovery']['passed']:
                    return self.respond(409, {'error': 'Run a successful recovery drill first'})
                restored = DATA / 'drills' / STATE['recovery']['run_id'] / 'restored.db'
                return self.respond(200, jobs(restored))
            assets = {'/': ('index.html','text/html; charset=utf-8'), '/style.css': ('style.css','text/css'), '/app.js': ('app.js','text/javascript')}
            if self.path in assets:
                filename, kind = assets[self.path]
                return self.respond(200, (ROOT / 'web' / filename).read_bytes(), kind)
            self.respond(404, {'error': 'Route not found'})

    def do_POST(self):
        if RECOVERY:
            return self.respond(403, {'error':'Recovered application is read only'})
        # Same origin + custom header prevents drive-by browser requests to localhost.
        origin = self.headers.get('Origin')
        allowed_origins = {'http://' + self.headers.get('Host','')}
        if os.environ.get('OPS_PUBLIC_ORIGIN'):
            allowed_origins.add(os.environ['OPS_PUBLIC_ORIGIN'])
        if self.headers.get('X-Ops-Demo') != '1' or (origin and origin not in allowed_origins):
            return self.respond(403, {'error': 'Use the local demo UI or X-Ops-Demo: 1 header'})
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 <= size <= 1024:
                return self.respond(413, {'error': 'Request too large'})
            body = json.loads(self.rfile.read(size) or b'{}')
            if not isinstance(body, dict):
                raise ValueError('Expected object')
        except (ValueError, json.JSONDecodeError):
            return self.respond(400, {'error': 'Invalid JSON object'})
        with LOCK:
            if self.path == '/api/scenario':
                selected = body.get('scenario')
                if not isinstance(selected,str) or selected not in FAULTS:
                    return self.respond(400, {'error': 'Unknown scenario'})
                STATE['scenario'] = selected
                with connect() as db:
                    db.execute("INSERT OR REPLACE INTO settings VALUES ('scenario',?)",(selected,))
                    store.record(db,'sample-job-service','lab','healthy' if selected=='healthy' else 'unhealthy',selected)
                event('Scenario changed', selected)
                return self.respond(200, status())
            if self.path == '/api/jobs':
                code = {'disk-pressure': 507, 'dependency-timeout': 504, 'worker-paused': 503}.get(STATE['scenario'])
                if code:
                    event('Job rejected', STATE['scenario'])
                    return self.respond(code, {'error': status()['diagnosis']})
                with connect() as db:
                    db.execute('INSERT INTO jobs(name,status) VALUES (?,?)', ('interactive-demo-job', 'complete'))
                event('Job completed', 'Record committed to SQLite')
                return self.respond(201, jobs())
            if self.path == '/api/recovery':
                try:
                    result = drill()
                    return self.respond(200 if result['passed'] else 500, result)
                except Exception as exc:
                    event('Recovery failed',type(exc).__name__)
                    return self.respond(500, {'error':'Recovery failed: '+type(exc).__name__})
            if self.path == '/api/incidents/ack':
                ident = body.get('id')
                if not isinstance(ident,int) or isinstance(ident,bool) or ident<1:
                    return self.respond(400, {'error':'Positive incident id required'})
                with connect() as db:
                    changed = db.execute('UPDATE incidents SET acknowledged_at=COALESCE(acknowledged_at,?) WHERE id=?',(time.time(),ident)).rowcount
                    if changed:
                        store.audit(db,'Incident acknowledged',str(ident))
                return self.respond(200 if changed else 404, {'acknowledged':bool(changed)})
            return self.respond(404, {'error': 'Route not found'})

def notify(message):
    if RECOVERY:
        return
    address=os.environ.get('NOTIFY_SOCKET')
    if not address:
        return
    if address.startswith('@'):
        address='\0'+address[1:]
    with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as channel:
        channel.connect(address)
        channel.sendall(message.encode())

class OperationsServer(ThreadingHTTPServer):
    request_queue_size=32
    def service_actions(self):
        # Only a progressing request loop with an available application lock
        # may renew the watchdog. An unrelated timer thread cannot hide a hang.
        if time.monotonic()-getattr(self,'last_watchdog',0)>=10 and LOCK.acquire(blocking=False):
            try:
                notify('WATCHDOG=1')
                self.last_watchdog=time.monotonic()
            finally:
                LOCK.release()

if __name__ == '__main__':
    if not RECOVERY:
        init()
        monitor_once()
        threading.Thread(target=monitor_loop,daemon=True).start()
    else:
        with connect() as db:
            setting = db.execute("SELECT value FROM settings WHERE key='scenario'").fetchone()
            STATE['scenario'] = setting[0] if setting else 'healthy'
    server = OperationsServer((os.environ.get('OPS_BIND', '127.0.0.1'), int(os.environ.get('OPS_PORT','8788'))), Handler)
    if RECOVERY:
        Path(os.environ['OPS_CHILD_READY']).write_text(json.dumps({'port':server.server_port,'pid':os.getpid()}))
    print('Zonkrik Operations Platform: http://127.0.0.1:8788', flush=True)
    if not RECOVERY:
        notify('READY=1')
    server.serve_forever()
