"""Parallel map of pure Arandu functions over classified scalar values."""
import ast
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from arandu.engine import Engine, Task, parse
from arandu.language import Interpreter, parse_program, name


def functions(source):
    if not isinstance(source, str) or len(source) > 20000:
        raise ValueError('código de função inválido')
    body, funcs = parse_program(source)
    if body or not funcs:
        raise ValueError('somente declarações fn são permitidas')
    def check(stmts):
        for s in stmts:
            if s[0] == 'print': raise ValueError('print não permitido em função distribuída')
            if s[0] in ('if', 'while'):
                check(s[2]); check(s[3])
    for _, stmts in funcs.values(): check(stmts)
    return funcs


def scalar(value):
    if type(value) not in (int, float, str, bool, type(None)):
        raise ValueError('somente valores escalares JSON')
    return Interpreter().checked(value)


def apply_function(source, fn, values):
    funcs = functions(source)
    if fn not in funcs or len(funcs[fn][0]) != 1:
        raise ValueError('map exige função com um parâmetro')
    if not isinstance(values, list) or len(values) != 1:
        raise ValueError('worker exige exatamente um item')
    interp = Interpreter(max_steps=10000)
    interp.functions = funcs; interp.steps = 0
    call = ast.Call(func=ast.Name(id=fn, ctx=ast.Load()), args=[ast.Constant(value=scalar(values[0]))], keywords=[])
    return scalar(interp.evaluate(call, {}, 0))


def parse_map(source):
    if len(source) > 100000: raise ValueError('programa grande demais')
    config, code, maps, outputs = [], [], [], []
    depth = 0; names = set(); phase = 0
    for lineno, line in enumerate(source.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith('#'): continue
        if depth:
            code.append(s)
            if s.startswith(('if ', 'while ')): depth += 1
            elif s == 'end': depth -= 1
            continue
        if s.startswith(('node ', 'policy ')) and phase == 0: config.append(s); continue
        if s.startswith('fn ') and phase <= 1: phase = 1; depth = 1; code.append(s); continue
        m = re.fullmatch(r'map ([A-Za-z][A-Za-z0-9_]*) = ([A-Za-z][A-Za-z0-9_]*) (public|restricted) (.+)', s)
        if m and phase <= 2:
            phase = 2; result, fn, label, raw = m.groups(); name(result)
            values = json.loads(raw)
            if result in names or not isinstance(values, list) or not 1 <= len(values) <= 1000:
                raise ValueError('map duplicado ou lista inválida (1 a 1000 itens)')
            maps.append((result, fn, label, [scalar(v) for v in values])); names.add(result); continue
        if s.startswith('show ') and s[5:] in names:
            phase = 3; outputs.append(s[5:]); continue
        raise ValueError(f'linha {lineno}: comando inválido ou fora de ordem')
    if depth or not maps: raise ValueError('função não encerrada ou map ausente')
    nodes, _, policies, _ = parse('\n'.join(config))
    code = '\n'.join(code); funcs = functions(code)
    for _, fn, _, _ in maps:
        if fn not in funcs or len(funcs[fn][0]) != 1: raise ValueError('map exige função com um parâmetro')
    return list(nodes.values()), policies, code, maps, outputs


def run_map(file, token, audit):
    nodes, policies, code, maps, outputs = parse_map(Path(file).read_text(encoding='utf-8'))
    engine = Engine(token, audit); results = {}
    for result, fn, label, values in maps:
        with ThreadPoolExecutor(max_workers=min(16, len(values))) as pool:
            futures = [pool.submit(engine.dispatch, Task(f'{result}[{i}]', 'apply', result, (code, fn)), (label, [value]), nodes, policies[label], i) for i, value in enumerate(values)]
            results[result] = [future.result() for future in futures]
    for result in outputs: print(f'{result} = {json.dumps(results[result], ensure_ascii=False)}')
    return results
