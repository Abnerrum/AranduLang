"""Stack-based Arandu VM. Executes bytecode without the source parser."""
import json
import math
import operator
from pathlib import Path

BIN = {'+': operator.add, '-': operator.sub, '*': operator.mul,
       '/': operator.truediv, '//': operator.floordiv, '%': operator.mod}
CMP = {'==': operator.eq, '!=': operator.ne, '<': operator.lt,
       '<=': operator.le, '>': operator.gt, '>=': operator.ge}


def scalar(v):
    if type(v) not in (int, float, str, bool, type(None)):
        raise ValueError('valor não escalar')
    if type(v) == int and v.bit_length() > 4096:
        raise ValueError('inteiro grande demais')
    if type(v) == float and not math.isfinite(v):
        raise ValueError('número não finito')
    if type(v) == str and len(v) > 100_000:
        raise ValueError('texto grande demais')
    return v


def binary(op, a, b):
    if op == '+' and type(a) == type(b) == str:
        return scalar(a + b)
    if type(a) not in (int, float) or type(b) not in (int, float):
        raise ValueError('operação exige números')
    return scalar(BIN[op](a, b))


class VM:
    def __init__(self, output=print, max_steps=300_000):
        self.output, self.max_steps = output, max_steps

    def run(self, program):
        if not isinstance(program, dict) or program.get('format') != 'arandu-bytecode' or program.get('version') != 1:
            raise ValueError('formato ou versão de bytecode inválidos')
        self.functions = program['functions']
        self.steps = 0
        env = {}
        self.frame(program['main'], env, 0)
        return env

    def frame(self, code, env, depth):
        if depth > 32:
            raise RuntimeError('limite de chamadas excedido')
        if not isinstance(code, list) or len(code) > 100_000:
            raise ValueError('instruções inválidas')
        stack, pc = [], 0

        def jump(target):
            if type(target) != int or not 0 <= target < len(code):
                raise ValueError('salto inválido')
            return target

        while 0 <= pc < len(code):
            self.steps += 1
            if self.steps > self.max_steps:
                raise RuntimeError('limite de execução excedido')
            instruction = code[pc]
            pc += 1
            if not isinstance(instruction, list) or not instruction:
                raise ValueError('instrução inválida')
            op, *args = instruction
            try:
                if op == 'CONST':
                    stack.append(scalar(args[0]))
                elif op == 'LOAD':
                    if args[0] not in env:
                        raise ValueError('variável indefinida: ' + args[0])
                    stack.append(env[args[0]])
                elif op in ('LET', 'SET'):
                    name = args[0]
                    if (name in env) == (op == 'LET'):
                        raise ValueError('declaração/atribuição inválida: ' + name)
                    env[name] = stack.pop()
                elif op == 'UNARY':
                    v = stack.pop()
                    if args[0] == 'not':
                        stack.append(not v)
                    elif args[0] in ('+', '-') and type(v) in (int, float):
                        stack.append(scalar(-v if args[0] == '-' else +v))
                    else:
                        raise ValueError('operação unária inválida')
                elif op in ('BINARY', 'COMPARE', 'CHAIN'):
                    b, a = stack.pop(), stack.pop()
                    if op == 'BINARY':
                        stack.append(binary(args[0], a, b))
                    else:
                        ok = CMP[args[0]](a, b)
                        if op == 'COMPARE':
                            stack.append(ok)
                        elif ok:
                            stack.append(b)
                        else:
                            stack.append(False)
                            pc = jump(args[1])
                elif op == 'BOOL':
                    stack.append(bool(stack.pop()))
                elif op == 'SHORT':
                    if args[0] not in ('and', 'or'):
                        raise ValueError('operador lógico inválido')
                    if bool(stack[-1]) == (args[0] == 'or'):
                        pc = jump(args[1])
                    else:
                        stack.pop()
                elif op == 'JUMP':
                    pc = jump(args[0])
                elif op == 'JFALSE':
                    if not stack.pop():
                        pc = jump(args[0])
                elif op == 'PRINT':
                    self.output(stack.pop())
                elif op == 'CALL':
                    name, count = args
                    if type(count) != int or not 0 <= count <= len(stack):
                        raise ValueError('quantidade de argumentos inválida')
                    if name not in self.functions:
                        raise ValueError('função indefinida: ' + name)
                    fn = self.functions[name]
                    if count != len(fn['params']):
                        raise ValueError('quantidade de argumentos inválida')
                    values = stack[-count:] if count else []
                    if count:
                        del stack[-count:]
                    stack.append(self.frame(fn['code'], dict(zip(fn['params'], values)), depth + 1))
                elif op == 'RETURN' and depth:
                    return stack.pop()
                elif op == 'HALT' and not depth:
                    return None
                else:
                    raise ValueError('opcode inválido: ' + str(op))
                if len(stack) > 4096:
                    raise RuntimeError('pilha excedida')
            except (IndexError, KeyError) as e:
                raise ValueError('bytecode inválido') from e
        raise ValueError('bytecode sem término')


def run_file(path, output=print):
    with Path(path).open('rb') as stream:
        data = stream.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError('bytecode grande demais')
    return VM(output=output).run(json.loads(data))
