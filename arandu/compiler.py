"""Arandu bytecode v1: compiler from native AST to stack instructions."""
import json
from pathlib import Path
from arandu.language import parse_program


class Compiler:
    def __init__(self):
        self.code = []

    def emit(self, op, *args):
        self.code.append([op, *args])
        return len(self.code) - 1

    def patch(self, index):
        self.code[index][-1] = len(self.code)

    def expression(self, node):
        kind = node[0]
        if kind == 'literal':
            self.emit('CONST', node[1])
        elif kind == 'name':
            self.emit('LOAD', node[1])
        elif kind == 'unary':
            self.expression(node[2])
            self.emit('UNARY', node[1])
        elif kind == 'binary':
            self.expression(node[2])
            if node[1] in ('and', 'or'):
                self.emit('BOOL')
                jump = self.emit('SHORT', node[1], -1)
                self.expression(node[3])
                self.emit('BOOL')
                self.patch(jump)
            else:
                self.expression(node[3])
                self.emit('BINARY', node[1])
        elif kind == 'compare':
            self.expression(node[1])
            jumps = []
            for i, (op, rhs) in enumerate(node[2]):
                self.expression(rhs)
                if i == len(node[2]) - 1:
                    self.emit('COMPARE', op)
                else:
                    jumps.append(self.emit('CHAIN', op, -1))
            for jump in jumps:
                self.patch(jump)
        elif kind == 'call':
            for arg in node[2]:
                self.expression(arg)
            self.emit('CALL', node[1], len(node[2]))
        else:
            raise ValueError('expressão não suportada: ' + kind)

    def statements(self, body):
        for stmt in body:
            kind = stmt[0]
            if kind in ('let', 'set'):
                self.expression(stmt[2])
                self.emit(kind.upper(), stmt[1])
            elif kind in ('print', 'return'):
                self.expression(stmt[1])
                self.emit(kind.upper())
            elif kind == 'if':
                self.expression(stmt[1])
                jump = self.emit('JFALSE', -1)
                self.statements(stmt[2])
                done = self.emit('JUMP', -1)
                self.patch(jump)
                self.statements(stmt[3])
                self.patch(done)
            elif kind == 'while':
                start = len(self.code)
                self.expression(stmt[1])
                done = self.emit('JFALSE', -1)
                self.statements(stmt[2])
                self.emit('JUMP', start)
                self.patch(done)
            else:
                raise ValueError('comando não suportado: ' + kind)

    def finish(self, body, function=False):
        self.statements(body)
        if function:
            self.emit('CONST', None)
            self.emit('RETURN')
        else:
            self.emit('HALT')
        return self.code


def compile_source(source):
    body, functions = parse_program(source)
    return {
        'format': 'arandu-bytecode',
        'version': 1,
        'main': Compiler().finish(body),
        'functions': {
            name: {'params': params, 'code': Compiler().finish(stmts, True)}
            for name, (params, stmts) in functions.items()
        }
    }


def compile_file(source, target=None):
    source = Path(source)
    target = Path(target) if target else source.with_suffix('.arbc')
    if source.resolve() == target.resolve():
        raise ValueError('arquivo de saída deve ser diferente do original')
    program = compile_source(source.read_text(encoding='utf-8'))
    data = json.dumps(program, ensure_ascii=False, allow_nan=False, indent=2)
    if len(data.encode('utf-8')) > 2_000_000:
        raise ValueError('bytecode grande demais')
    target.write_text(data + '\n', encoding='utf-8')
    return target
