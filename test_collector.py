import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import collector

class CollectorTests(unittest.TestCase):
    def test_local_mode_uses_no_self_ssh(self):
        success=subprocess.CompletedProcess('python',0,json.dumps({'captured_at':1,'services':[]}),'')
        with tempfile.TemporaryDirectory() as folder, patch.object(collector.subprocess,'run',return_value=success) as run:
            report=collector.collect({'mode':'local'},Path(folder)/'status.json')
            self.assertEqual(run.call_args.args[0][0],'timeout')
            self.assertEqual(report['transport']['mode'],'local')
            self.assertTrue(report['transport']['successful'])
    def test_timeout_retry_success_without_debug_disclosure(self):
        config={'identity':'private-key-path','known_hosts':'trusted-hosts','host_key_alias':'pinned-alias','destination':'test-target'}
        failure=subprocess.TimeoutExpired('ssh',26,stderr=b'Connection established\nSending command: private command')
        success=subprocess.CompletedProcess('ssh',0,json.dumps({'captured_at':1,'services':[]}),'private debug data')
        with tempfile.TemporaryDirectory() as folder, patch.object(collector.subprocess,'run',side_effect=[failure,success]) as run, patch.object(collector.time,'sleep'):
            dest=Path(folder)/'status.json'
            report=collector.collect(config,dest)
            self.assertTrue(report['transport']['successful'])
            self.assertEqual(report['transport']['attempts'],2)
            self.assertEqual(report['transport']['failures'][0]['phase'],'remote_execution')
            self.assertNotIn('private',dest.read_text())
            args=run.call_args.args[0]
            self.assertIn('StrictHostKeyChecking=yes',args)
            self.assertIn('ServerAliveCountMax=2',args)

    def test_failed_transport_is_not_healthy(self):
        config={'identity':'test','known_hosts':'test','host_key_alias':'test','destination':'test'}
        failure=subprocess.CompletedProcess('ssh',255,'','connect failed')
        with tempfile.TemporaryDirectory() as folder, patch.object(collector.subprocess,'run',return_value=failure), patch.object(collector.time,'sleep'):
            report=collector.collect(config,Path(folder)/'status.json')
            self.assertFalse(report['transport']['successful'])
            self.assertEqual(report['transport']['attempts'],2)
            self.assertEqual(report['services'],[])
            self.assertIn('connection/ssh_exit_255',report['error'])

if __name__=='__main__':unittest.main()
