"""Private host-side SSH collector. Config and output stay outside published source."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import sys
import socket

def collect(config, destination):
    started = time.monotonic()
    local = config.get('mode') == 'local'
    command = (['timeout','--signal=TERM','--kill-after=2s','18s',sys.executable,'-u','-'] if local else
              ['ssh', '-v', '-T', '-i', config['identity'], '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', '-o', 'StrictHostKeyChecking=yes',
               '-o', 'UserKnownHostsFile=' + config['known_hosts'], '-o', 'HostKeyAlias=' + config['host_key_alias'],
               '-o', 'ConnectTimeout=6', '-o', 'ConnectionAttempts=1',
               '-o', 'ServerAliveInterval=4', '-o', 'ServerAliveCountMax=2',
               config['destination'], 'timeout --signal=TERM --kill-after=2s 18s python3 -u -'])
    report = None
    errors = []
    attempts = 0
    # One bounded retry; still fits within the 60 second collection period.
    for attempt in range(2):
        attempts += 1
        try:
            probe_source = Path(__file__).with_name('remote_probe.py').read_text().replace('PEER_CONFIG = None','PEER_CONFIG = '+repr(config.get('peer')))
            result = subprocess.run(command, input=probe_source,
                                    text=True, capture_output=True, timeout=26,
                                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            if result.returncode:
                phase = 'remote_execution' if 'Sending command:' in result.stderr else 'authentication' if 'Connection established' in result.stderr else 'connection'
                reason = 'remote_deadline' if result.returncode in (124,137) else 'ssh_exit_' + str(result.returncode)
                errors.append({'phase':phase,'reason':reason})
            else:
                report = json.loads(result.stdout)
                if not isinstance(report,dict) or not isinstance(report.get('services'),list):
                    raise ValueError('Invalid report')
                break
        except subprocess.TimeoutExpired as exc:
            trace = exc.stderr or b''
            if isinstance(trace,bytes): trace = trace.decode(errors='replace')
            phase = 'remote_execution' if 'Sending command:' in trace else 'authentication' if 'Connection established' in trace else 'connection'
            errors.append({'phase':phase,'reason':'client_deadline'})
        except (OSError,ValueError):
            errors.append({'phase':'client','reason':'invalid_report_or_client_error'})
        if attempt == 0:
            time.sleep(1)
    if report is None:
        report = {'captured_at':time.time(),'source':'Zonkrik Lenovo via SSH','services':[],
                  'error':('Local' if local else 'SSH')+' collector unavailable: ' + errors[-1]['phase'] + '/' + errors[-1]['reason']}
    report['source'] = 'Zonkrik Lenovo local collector' if local else 'Zonkrik Lenovo via SSH'
    report['transport'] = {'successful':not bool(report.get('error')),'attempts':attempts,
                           'mode':'local' if local else 'ssh','collector_host':socket.gethostname(),
                           'duration_seconds':round(time.monotonic()-started,3),'failures':errors}
    destination.parent.mkdir(parents=True, exist_ok=True)
    pending = destination.with_suffix('.'+str(os.getpid())+'.pending')
    pending.write_text(json.dumps(report), encoding='utf-8')
    if os.name != 'nt':
        os.chmod(pending, 0o640)
    os.replace(pending, destination)
    return report

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    parser.add_argument('--output', default='runtime/monitor/status.json')
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text(encoding='utf-8-sig'))
    while True:
        cycle_started = time.monotonic()
        report = collect(config, Path(args.output))
        if __import__('sys').stdout is not None:
            print(json.dumps({'captured_at':report['captured_at'], 'states':{s['id']:s['state'] for s in report['services']},
                              'transport':report['transport'],'error':report.get('error')}), flush=True)
        if args.once:
            break
        time.sleep(max(1,60-(time.monotonic()-cycle_started)))
