import tempfile, unittest, json
from pathlib import Path
from arandu.engine import parse, compute, Engine, Task, Node

class Tests(unittest.TestCase):
    def test_graph(self):
        data=[['A','B'],['B','C'],['D','E']]
        self.assertEqual(compute('degree',data,[]),{'A':1,'B':2,'C':1,'D':1,'E':1})
        self.assertEqual(compute('components',data,[]),[['A','B','C'],['D','E']])
    def test_mean(self): self.assertEqual(compute('mean',[{'x':2},{'x':4}],['x']),3)
    def test_frequency(self): self.assertEqual(compute('frequency',[{'x':'a'},{'x':'a'}],['x']),{'a':2})
    def test_policy(self):
        with self.assertRaises(ValueError): parse('policy restricted cloud')
    def test_local_boundary(self):
        with self.assertRaises(ValueError): parse('node n local http://example.org')
    def test_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'log'; eng=Engine('test',path)
            with self.assertRaises(RuntimeError): eng.dispatch(Task('x','mean','d',('x',)),('restricted',[]),[Node('remote','cloud','http://example.org')],{'local'},0)
            self.assertEqual(json.loads(path.read_text())['status'],'blocked')
    def test_parse(self):
        n,d,p,s=parse('node n local http://127.0.0.1:1\ndata d public "d.json"\nparallel\ntask a = degree d\nend\nshow a')
        self.assertEqual(s[0][1][0].op,'degree')

if __name__=='__main__': unittest.main()
