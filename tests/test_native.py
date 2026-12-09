import unittest, threading, json
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from arandu.syntax import tokenize, expression
from arandu.language import Interpreter
from arandu.server import make_server, execute

class NativeTests(unittest.TestCase):
    def test_tokens(self): self.assertEqual([t.value for t in tokenize('10 + 20')],['10','+','20',''])
    def test_native_tree(self): self.assertEqual(expression('2 + 3 * 4'),('binary','+',('literal',2),('binary','*',('literal',3),('literal',4))))
    def test_compare(self): self.assertTrue(Interpreter().run('let x = 1 < 2 < 3 and not false')['x'])
    def test_strings(self): self.assertEqual(Interpreter().run('let x = "a" + "b"')['x'],'ab')
    def test_reject(self):
        for s in ('1 ** 2','(1).x','__import__("os")','[1]'):
            with self.subTest(s=s), self.assertRaises(ValueError): expression(s)
    def test_server_execute(self): self.assertEqual(execute('print 2 * 3'),['6'])
    def test_output_limit(self):
        with self.assertRaises(RuntimeError): execute('let x = 0\nwhile true\nprint "12345678901234567890123456789012345678901234567890"\nend')
    def test_http(self):
        with make_server(0) as server:
            t=threading.Thread(target=server.serve_forever,daemon=True);t.start();url=f'http://127.0.0.1:{server.server_port}'
            try:
                with urlopen(url+'/health',timeout=3) as r: self.assertEqual(json.load(r)['status'],'ok')
                with urlopen(url+'/',timeout=3) as r: self.assertIn(b'Arandu Studio',r.read())
                req=Request(url+'/api/run',data=b'{"code":"print 42"}',headers={'Content-Type':'application/json','X-Arandu-Studio':'1'})
                with urlopen(req,timeout=3) as r: self.assertEqual(json.load(r)['output'],['42'])
                req=Request(url+'/api/run',data=b'{"code":"print 42"}',headers={'Content-Type':'application/json'})
                with self.assertRaises(HTTPError) as err: urlopen(req,timeout=3)
                self.assertEqual(err.exception.code,403)
            finally: server.shutdown();t.join()
