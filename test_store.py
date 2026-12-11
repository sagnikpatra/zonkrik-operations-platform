import sqlite3
import tempfile
from pathlib import Path
import unittest
import store

class IncidentTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        store.initialize(self.db)

    def tearDown(self):
        self.db.close()

    def test_deduplicate_ack_unknown_resolve_reopen(self):
        for _ in range(3): store.record(self.db,'api','live','unhealthy','Timeout')
        self.assertEqual(len(store.incidents(self.db)),1)
        self.db.execute('UPDATE incidents SET acknowledged_at=100 WHERE id=1')
        store.record(self.db,'api','live','unknown','Stale')
        incident=store.incidents(self.db)[0]
        self.assertIsNone(incident['resolved_at'])
        self.assertEqual(incident['acknowledged_at'],100)
        store.record(self.db,'api','live','healthy','Recovered')
        self.assertIsNotNone(store.incidents(self.db)[0]['resolved_at'])
        store.record(self.db,'api','live','unhealthy','New outage')
        self.assertEqual(len(store.incidents(self.db)),2)

    def test_scope_isolation(self):
        store.record(self.db,'api','live','unhealthy','Live outage')
        store.record(self.db,'api','lab','healthy','Simulation cleared')
        self.assertIsNone(store.incidents(self.db)[0]['resolved_at'])

    def test_stale_fresh_and_no_duplicate_sample(self):
        report={'captured_at':1000,'services':[{'id':'api','state':'unhealthy','detail':'Failure'}]}
        self.assertTrue(store.ingest(self.db,report,1001)['fresh'])
        store.ingest(self.db,report,1002)
        self.assertEqual(self.db.execute('SELECT count(*) FROM checks').fetchone()[0],2)
        stale=store.ingest(self.db,report,1200)
        self.assertFalse(stale['fresh'])
        self.assertEqual(stale['services'][0]['state'],'unknown')
        self.assertIsNone(next(i for i in store.incidents(self.db) if i['service']=='api')['resolved_at'])
        report={'captured_at':1201,'services':[{'id':'api','state':'healthy','detail':'Recovered'}]}
        store.ingest(self.db,report,1202)
        self.assertTrue(all(i['resolved_at'] is not None for i in store.incidents(self.db)))

    def test_persists_after_reconnect(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'history.db'
            db=sqlite3.connect(path)
            store.initialize(db)
            store.record(db,'api','live','unhealthy','Failure')
            store.audit(db,'Test','Persisted')
            db.commit();db.close()
            db=sqlite3.connect(path)
            self.assertEqual(store.incidents(db)[0]['detail'],'Failure')
            self.assertEqual(db.execute('SELECT count(*) FROM audit').fetchone()[0],1)
            db.close()

if __name__=='__main__':unittest.main()
