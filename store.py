"""Persistent monitoring/incident repository. All writes use transactions."""
import json
import sqlite3
import time

EXPECTED = [
    {'id':'homeserveer-host','label':'Homeserveer host telemetry','coverage':'SSH host identity and root free space; no application workflow'},
    {'id':'immich','label':'Immich API ping','coverage':'Health endpoint only; no signed-in workflow'},
    {'id':'n8n','label':'n8n readiness','coverage':'Health endpoint only; no workflow execution'},
    {'id':'navidrome','label':'Navidrome ping','coverage':'Health endpoint only; no playback verification'},
    {'id':'superapp-process','label':'Superapp systemd process','coverage':'Process state only; not application readiness'},
    {'id':'root-reserve','label':'Lenovo root storage reserve','coverage':'Root filesystem free space only'},
]

def initialize(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, time REAL NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS checks(id INTEGER PRIMARY KEY, time REAL NOT NULL, service TEXT NOT NULL, scope TEXT NOT NULL, state TEXT NOT NULL, detail TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY, service TEXT NOT NULL, scope TEXT NOT NULL, opened_at REAL NOT NULL, resolved_at REAL, acknowledged_at REAL, detail TEXT NOT NULL);
    CREATE UNIQUE INDEX IF NOT EXISTS one_open_incident ON incidents(service,scope) WHERE resolved_at IS NULL;
    CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY, time REAL NOT NULL, report TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    ''')

def record(db, service, scope, state, detail, timestamp=None):
    timestamp = timestamp or time.time()
    db.execute('INSERT INTO checks(time,service,scope,state,detail) VALUES (?,?,?,?,?)', (timestamp,service,scope,state,detail))
    current = db.execute('SELECT id FROM incidents WHERE service=? AND scope=? AND resolved_at IS NULL',(service,scope)).fetchone()
    if state == 'unhealthy' and current is None:
        db.execute('INSERT INTO incidents(service,scope,opened_at,detail) VALUES (?,?,?,?)',(service,scope,timestamp,detail))
    if state == 'healthy' and current:
        db.execute('UPDATE incidents SET resolved_at=? WHERE id=?',(timestamp,current[0]))
    # Unknown data never resolves a known failure.

def incidents(db):
    db.row_factory = sqlite3.Row
    return [dict(row) for row in db.execute('SELECT * FROM incidents ORDER BY id DESC LIMIT 100')]

def audit(db, action, detail):
    db.execute('INSERT INTO audit(time,action,detail) VALUES (?,?,?)',(time.time(),action,detail))

def history(db):
    db.row_factory = sqlite3.Row
    return [dict(row) for row in db.execute('SELECT * FROM checks ORDER BY id DESC LIMIT 200')]

def ingest(db, report, current_time=None):
    current_time = current_time or time.time()
    captured = report.get('captured_at', 0)
    fresh = isinstance(captured, (int,float)) and -10 <= current_time-captured <= 150
    old = db.execute("SELECT value FROM settings WHERE key='monitor_capture'").fetchone()
    if fresh and not report.get('error') and report.get('services'):
        if old is None or old[0] != str(captured):
            for service in report['services']:
                record(db,service['id'],'live',service['state'],service['detail'],captured)
            record(db,'collector','live','healthy','Fresh SSH collector report',captured)
            db.execute("INSERT OR REPLACE INTO settings VALUES ('monitor_capture',?)",(str(captured),))
            db.execute("INSERT OR REPLACE INTO settings VALUES ('monitor_last_good',?)",(json.dumps(report),))
        return {**report, 'fresh':True}
    # Stale and missing data is unknown, never healthy.
    previous = db.execute("SELECT value FROM settings WHERE key='collector_unknown'").fetchone()
    bucket = str(int(current_time//60))
    if previous is None or previous[0] != bucket:
        record(db,'collector','live','unhealthy','Telemetry missing, stale or collector failed',current_time)
        db.execute("INSERT OR REPLACE INTO settings VALUES ('collector_unknown',?)",(bucket,))
    last_good = db.execute("SELECT value FROM settings WHERE key='monitor_last_good'").fetchone()
    last_services = report.get('services') or (json.loads(last_good[0])['services'] if last_good else EXPECTED)
    services = [{**s,'state':'unknown','detail':'Telemetry unavailable or stale'} for s in last_services]
    return {**report,'services':services,'fresh':False}
