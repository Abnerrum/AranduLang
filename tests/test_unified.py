import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from arandu.engine import compute
from arandu.unified import prepare, run


class UnifiedTests(unittest.TestCase):
    def execute(self, source, token=''):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'program.aru'
            file.write_text(source, encoding='utf-8')
            (file.parent / 'scores.json').write_text('[{"score": 2}, {"score": 4}]', encoding='utf-8')
            output = []
            calls = []

            def dispatch(task, dataset, nodes, allowed, index):
                calls.append((dataset[0], set(allowed)))
                return compute(task.op, dataset[1], task.args)

            with patch('arandu.unified.Engine') as engine:
                engine.return_value.dispatch.side_effect = dispatch
                result = run(file, token, file.parent / 'audit.jsonl', output.append)
            return result, output, calls

    def test_local_no_token(self):
        result, output, calls = self.execute('let x = 2\nwhile x < 4\n set x = x + 1\nend\nprint x')
        self.assertEqual(result['local'], {'x': 4})
        self.assertEqual(output, [4])
        self.assertEqual(calls, [])

    def test_mixed_execution(self):
        source = '''node campus local http://127.0.0.1:8761
node cloud_demo cloud http://127.0.0.1:8762
data scores restricted "scores.json"
fn square(x)
    return x * x
end
let x = square(5)
print x
parallel # compatible
    task average = mean scores score
end # compatible
show average
map squares = square public [1, 2, 3]
show squares
map private_squares = square restricted [4]
show private_squares
print x + 1'''
        result, output, calls = self.execute(source, 'x' * 20)
        self.assertEqual(result['distributed'], {'average': 3, 'squares': [1, 4, 9], 'private_squares': [16]})
        self.assertEqual(output, [25, 'average = 3', 'squares = [1, 4, 9]', 'private_squares = [16]', 26])
        self.assertTrue(all(zones == {'local'} for label, zones in calls if label == 'restricted'))

    def test_show_before_result(self):
        with self.assertRaisesRegex(ValueError, 'indefinido'):
            prepare('show missing')

    def test_distributed_requires_token(self):
        with self.assertRaisesRegex(ValueError, 'ARANDU_TOKEN'):
            self.execute('node n local http://127.0.0.1:8761\nfn f(x)\nreturn x\nend\nmap a = f public [1]')

    def test_duplicate_across_modes(self):
        with self.assertRaisesRegex(ValueError, 'duplicado'):
            prepare('node n local http://127.0.0.1:8761\ndata scores public "scores.json"\nfn f(x)\nreturn x\nend\ntask a = mean scores score\nmap a = f public [1]')

    def test_distributed_function_cannot_print(self):
        with self.assertRaisesRegex(ValueError, 'print'):
            prepare('node n local http://127.0.0.1:8761\nfn f(x)\nprint x\nreturn x\nend\nmap a = f public [1]')


if __name__ == '__main__':
    unittest.main()
