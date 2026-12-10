import tempfile
import unittest
from pathlib import Path

from arandu.compiler import compile_source, compile_file
from arandu.language import Interpreter
from arandu.vm import VM, run_file


class BytecodeTests(unittest.TestCase):
    def parity(self, source):
        expected, actual = [], []
        env = Interpreter(output=expected.append).run(source)
        vm_env = VM(output=actual.append).run(compile_source(source))
        self.assertEqual(actual, expected)
        self.assertEqual(vm_env, env)
        return actual

    def test_loop_and_function(self):
        self.assertEqual(self.parity('''fn square(x)
    return x * x
end
let total = 0
let i = 1
while i <= 5
    set total = total + square(i)
    set i = i + 1
end
if total == 55
    print "OK"
else
    print "ERRO"
end
print total'''), ['OK', 55])

    def test_short_circuit(self):
        self.assertEqual(self.parity('''print false and missing
print true or missing
print 3 < 2 < missing
print 1 < 2 < 3'''), [False, True, False, True])

    def test_recursion_and_implicit_return(self):
        self.assertEqual(self.parity('''fn fact(n)
    if n <= 1
        return 1
    end
    return n * fact(n - 1)
end
fn empty()
    let x = 1
end
print fact(6)
print empty()'''), [720, None])

    def test_arithmetic_and_types(self):
        self.assertEqual(self.parity('''print -3 // 2
print 7 % 3
print "Arandu" + "Lang"
print not false
print 2.5 / 2'''), [-2, 1, 'AranduLang', True, 1.25])

    def test_step_limit(self):
        with self.assertRaisesRegex(RuntimeError, 'limite'):
            VM(max_steps=50).run(compile_source('while true\nend'))

    def test_bad_bytecode(self):
        with self.assertRaises(ValueError):
            VM().run({'format': 'arandu-bytecode', 'version': 1,
                      'functions': {}, 'main': [['JUMP', 100]]})

    def test_file_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'example.aru'
            src.write_text('print 42', encoding='utf-8')
            path = compile_file(src)
            self.assertEqual(path.suffix, '.arbc')
            output = []
            run_file(path, output.append)
            self.assertEqual(output, [42])

    def test_invalid_assignment(self):
        with self.assertRaises(ValueError):
            VM().run(compile_source('set x = 1'))


if __name__ == '__main__':
    unittest.main()
