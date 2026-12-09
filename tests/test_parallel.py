import contextlib
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.request import urlopen
from arandu.parallel import apply_function, parse_map, run_map

CODE = 'fn square(x)\nreturn x*x\nend'

class MapTests(unittest.TestCase):
    def test_apply(self): self.assertEqual(apply_function(CODE,'square',[7]),49)
    def test_reject_print(self):
        with self.assertRaises(ValueError): apply_function('fn f(x)\nif true\nprint x\nend\nreturn x\nend','f',[1])
    def test_reject_top_level(self):
        with self.assertRaises(ValueError): apply_function(CODE+'\nprint 1','square',[1])
    def test_reject_host(self):
        with self.assertRaises(ValueError): apply_function('fn f(x)\nreturn __import__("os")\nend','f',[1])
    def test_reject_multiple_items(self):
        with self.assertRaises(ValueError): apply_function(CODE,'square',[1,2])
    def test_parse(self):
        nodes, policies, _, maps, outputs = parse_map('node n local http://127.0.0.1:1\n'+CODE+'\nmap x = square restricted [2,3]\nshow x')
        self.assertEqual(policies['restricted'],{'local'}); self.assertEqual(maps[0][3],[2,3]); self.assertEqual(outputs,['x'])
    def test_reject_nested_data(self):
        with self.assertRaises(ValueError): parse_map('node n local http://127.0.0.1:1\n'+CODE+'\nmap x = square public [[2]]')
    def test_two_workers_and_failover(self):
        token='test-token-long-enough'; procs=[]; ports=[]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); audit=p/'audit.jsonl'; program=p/'map.aru'
            try:
                for zone in ('local','cloud'):
                    with socket.socket() as sock:
                        sock.bind(('127.0.0.1',0)); port=sock.getsockname()[1]
                    proc=subprocess.Popen([sys.executable,'-m','arandu','worker','--port',str(port),'--zone',zone],env=dict(os.environ,ARANDU_TOKEN=token),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    procs.append(proc); ports.append(port)
                    for _ in range(100):
                        if proc.poll() is not None: self.fail('worker exited')
                        try:
                            with urlopen(f'http://127.0.0.1:{port}/health',timeout=.2): break
                        except OSError: time.sleep(.03)
                    else: self.fail('worker not ready')
                program.write_text(f'node localnode local http://127.0.0.1:{ports[0]}\nnode cloudnode cloud http://127.0.0.1:{ports[1]}\n'+CODE+'\nmap a = square public [1,2,3,4]\nmap b = square restricted [5,6]\n')
                self.assertEqual(run_map(program,token,audit),{'a':[1,4,9,16],'b':[25,36]})
                events=[json.loads(l) for l in audit.read_text().splitlines()]
                self.assertEqual({e['zone'] for e in events if e['status']=='dispatch' and e['label']=='public'},{'local','cloud'})
                self.assertEqual({e['zone'] for e in events if e['status']=='dispatch' and e['label']=='restricted'},{'local'})
                procs[1].terminate(); procs[1].wait(timeout=5)
                audit.unlink()
                self.assertEqual(run_map(program,token,audit)['a'],[1,4,9,16])
                self.assertIn('retry',[json.loads(l)['status'] for l in audit.read_text().splitlines()])
                procs[0].terminate(); procs[0].wait(timeout=5)
                with self.assertRaises(RuntimeError): run_map(program,token,audit)
            finally:
                for proc in procs:
                    if proc.poll() is None: proc.terminate(); proc.wait(timeout=5)
