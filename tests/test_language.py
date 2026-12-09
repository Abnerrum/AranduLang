import unittest
from arandu.language import Interpreter, parse_program

class LanguageTests(unittest.TestCase):
    def test_math(self):
        self.assertEqual(Interpreter().run('let x = 2 + 3 * 4')['x'],14)
    def test_branch(self):
        out=[]; Interpreter(out.append).run('if false\nprint 1\nelse\nprint 2\nend'); self.assertEqual(out,[2])
    def test_loop(self):
        self.assertEqual(Interpreter().run('let x = 0\nwhile x < 3\nset x = x + 1\nend')['x'],3)
    def test_functions(self):
        self.assertEqual(Interpreter().run('fn double(x)\nreturn x*2\nend\nlet y = double(4)')['y'],8)
    def test_scope(self):
        with self.assertRaises(ValueError): Interpreter().run('let x = 1\nfn f()\nreturn x\nend\nlet y = f()')
    def test_unknown(self):
        with self.assertRaises(ValueError): Interpreter().run('print missing')
    def test_no_host_execution(self):
        for code in ('print (1).__class__','print __import__("os")','print [x for x in y]'):
            with self.subTest(code=code),self.assertRaises(ValueError): Interpreter().run(code)
    def test_unclosed(self):
        with self.assertRaises(ValueError): parse_program('if true\nprint 1')
    def test_step_limit(self):
        with self.assertRaises(RuntimeError): Interpreter(max_steps=50).run('while true\nend')
    def test_recursion_limit(self):
        with self.assertRaises(RuntimeError): Interpreter().run('fn f()\nreturn f()\nend\nprint f()')
    def test_redeclare(self):
        with self.assertRaises(ValueError): Interpreter().run('let x = 1\nlet x = 2')
    def test_boolean_short_circuit(self):
        self.assertEqual(Interpreter().run('let x = false and missing')['x'],False)
