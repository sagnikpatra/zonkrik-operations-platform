import threading
import unittest
from unittest.mock import patch
import app

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.acquired=threading.Event();self.release=threading.Event()
        def hold():
            with app.LOCK:
                self.acquired.set();self.release.wait(3)
        self.worker=threading.Thread(target=hold)
        self.worker.start();self.assertTrue(self.acquired.wait(1))

    def tearDown(self):
        self.release.set();self.worker.join(2)

    def test_liveness_does_not_wait_for_application_lock(self):
        handler=object.__new__(app.Handler);handler.path='/api/live'
        responses=[];done=threading.Event()
        handler.respond=lambda code,value:responses.append((code,value))
        def request():
            handler.do_GET();done.set()
        thread=threading.Thread(target=request);thread.start()
        try:
            self.assertTrue(done.wait(.5),'Liveness waited for busy application lock')
            self.assertEqual(responses,[(200,{'alive':True})])
        finally:
            self.release.set();thread.join(2)

    def test_busy_application_cannot_renew_watchdog(self):
        server=object.__new__(app.OperationsServer)
        with patch.object(app,'notify') as notify, patch.object(app.time,'monotonic',return_value=20):
            server.service_actions();notify.assert_not_called()
            self.release.set();self.worker.join(1)
            server.service_actions();notify.assert_called_once_with('WATCHDOG=1')

if __name__=='__main__':unittest.main()
