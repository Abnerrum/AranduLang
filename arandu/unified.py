"""Unified CLI runtime. Local state and classified distributed results stay separate."""
import json
import shlex
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from arandu.engine import Engine, Task, parse
from arandu.language import Interpreter, parse_program
from arandu.parallel import parse_map


def units(source):
    """Split only at top-level boundaries; retain nested local blocks."""
    if len(source) > 100_000:
        raise ValueError('programa grande demais')
    block, depth, distributed_block = [], 0, False
    for lineno, line in enumerate(source.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith('#'):
            continue
        if depth:
            if distributed_block:
                words = shlex.split(s, comments=True)
                s = ' '.join(words) if words == ['end'] else s
            block.append(line)
            if s.startswith(('if ', 'while ', 'fn ')) or s == 'parallel':
                depth += 1
            elif s == 'end':
                depth -= 1
            if depth == 0:
                yield '\n'.join(block)
                block = []
            continue
        is_parallel = s.split(None, 1)[0] == 'parallel' and shlex.split(s, comments=True) == ['parallel']
        if s.startswith(('fn ', 'if ', 'while ')) or is_parallel:
            block, depth, distributed_block = [line], 1, is_parallel
        else:
            yield line
    if depth:
        raise ValueError('bloco sem end')


def prepare(source):
    config, funcs, local, tasks, maps, plan = [], [], [], [], [], []
    for unit in units(source):
        first = unit.strip().split(None, 1)[0]
        if first in ('node', 'policy', 'data'):
            config.append(unit)
        elif first == 'fn':
            funcs.append(unit)
        elif first in ('task', 'parallel'):
            plan.append(('task', len(tasks)))
            tasks.append(unit)
        elif first == 'map':
            plan.append(('map', len(maps)))
            maps.append(unit)
        elif first == 'show':
            words = shlex.split(unit, comments=True)
            if len(words) != 2:
                raise ValueError('show exige um resultado')
            plan.append(('show', words[1]))
        else:
            body, _ = parse_program(unit)
            plan.append(('local', len(local)))
            local.append(body)

    _, functions = parse_program('\n'.join(funcs))
    nodes, specs, policies, groups = {}, {}, {}, []
    if config or tasks or maps:
        nodes, specs, policies, groups = parse('\n'.join(config + tasks))
    mapped = []
    function_source = '\n'.join(funcs)
    if maps:
        map_config = [u for u in config if u.strip().split(None, 1)[0] != 'data']
        _, _, _, mapped, _ = parse_map('\n'.join(map_config + funcs + maps))

    seen = set()
    for kind, payload in plan:
        names = []
        if kind == 'task':
            names = [t.name for t in groups[payload][1]]
        elif kind == 'map':
            names = [mapped[payload][0]]
        elif kind == 'show' and payload not in seen:
            raise ValueError('resultado indefinido: ' + payload)
        for result in names:
            if result in seen:
                raise ValueError('resultado duplicado: ' + result)
            seen.add(result)
    return list(nodes.values()), specs, policies, groups, mapped, function_source, functions, local, plan


def run(file, token='', audit='audit.jsonl', output=print):
    file = Path(file).resolve()
    nodes, specs, policies, groups, maps, code, functions, local, plan = prepare(
        file.read_text(encoding='utf-8')
    )
    distributed = bool(groups or maps)
    if distributed and len(token) < 16:
        raise ValueError('defina ARANDU_TOKEN com pelo menos 16 caracteres')
    datasets = {
        n: (label, json.loads((file.parent / path).read_text(encoding='utf-8')))
        for n, (label, path) in specs.items()
    } if distributed else {}
    engine = Engine(token, audit) if distributed else None
    interp = Interpreter(output=output)
    interp.functions, interp.steps = functions, 0
    env, results = {}, {}
    for kind, payload in plan:
        if kind == 'local':
            interp.execute(local[payload], env)
        elif kind == 'show':
            output(f'{payload} = {json.dumps(results[payload], ensure_ascii=False)}')
        elif kind == 'task':
            group = groups[payload][1]
            with ThreadPoolExecutor(max_workers=min(16, len(group))) as pool:
                jobs = [
                    (t.name, pool.submit(engine.dispatch, t, datasets[t.dataset],
                     nodes, policies[datasets[t.dataset][0]], i))
                    for i, t in enumerate(group)
                ]
                for result, job in jobs:
                    results[result] = job.result()
        elif kind == 'map':
            result, fn, label, values = maps[payload]
            with ThreadPoolExecutor(max_workers=min(16, len(values))) as pool:
                jobs = [
                    pool.submit(engine.dispatch, Task(f'{result}[{i}]', 'apply',
                    result, (code, fn)), (label, [value]), nodes, policies[label], i)
                    for i, value in enumerate(values)
                ]
                results[result] = [job.result() for job in jobs]
    return {'local': env, 'distributed': results}
