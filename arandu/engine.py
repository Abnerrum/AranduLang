"""AranduLang 0.1: declarative task DSL; no arbitrary Python execution."""
import json, shlex, time, statistics, math
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.parse import urlparse
from threading import Lock

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

OPENER = build_opener(ProxyHandler({}), NoRedirect())

OPS = {'mean': 1, 'frequency': 1, 'degree': 0, 'components': 0}

@dataclass(frozen=True)
class Node:
    name: str
    zone: str
    url: str

@dataclass(frozen=True)
class Task:
    name: str
    op: str
    dataset: str
    args: tuple


def parse(source):
    nodes, datasets, policies, statements = {}, {}, {'public': {'local', 'cloud'}, 'restricted': {'local'}}, []
    group = None
    results = set()
    for line_no, line in enumerate(source.splitlines(), 1):
        try:
            p = shlex.split(line, comments=True)
            if not p: continue
            cmd = p[0]
            if cmd == 'node' and len(p) == 4 and group is None:
                _, name, zone, url = p
                u = urlparse(url)
                if zone not in {'local','cloud'} or u.scheme not in {'http','https'} or not u.netloc or name in nodes: raise ValueError('nó inválido ou duplicado')
                if zone == 'local' and u.hostname not in {'localhost','127.0.0.1','::1'}: raise ValueError('nó local deve usar loopback no protótipo')
                nodes[name] = Node(name, zone, url.rstrip('/'))
            elif cmd == 'data' and len(p) == 4 and group is None:
                _, name, label, file = p
                if label not in policies or name in datasets: raise ValueError('dados inválidos ou duplicados')
                datasets[name] = (label, file)
            elif cmd == 'policy' and len(p) == 3 and group is None:
                _, label, zones = p
                allowed = set(zones.split(','))
                if label not in policies or not allowed or not allowed <= {'local','cloud'} or (label == 'restricted' and allowed != {'local'}): raise ValueError('política inválida; restricted exige local')
                policies[label] = allowed
            elif p == ['parallel'] and group is None: group = []
            elif p == ['end'] and group is not None:
                if not group: raise ValueError('bloco vazio')
                statements.append(('parallel', group)); group = None
            elif cmd == 'task' and len(p) >= 5 and p[2] == '=':
                _, name, _, op, dataset, *args = p
                if op not in OPS or len(args) != OPS[op] or dataset not in datasets or name in results: raise ValueError('tarefa inválida, operação desconhecida ou nome repetido')
                t = Task(name,op,dataset,tuple(args)); results.add(name)
                if group is not None: group.append(t)
                else: statements.append(('parallel',[t]))
            elif cmd == 'show' and len(p) == 2 and group is None and p[1] in results: statements.append(('show',p[1]))
            else: raise ValueError('sintaxe inválida')
        except ValueError as e: raise ValueError(f'linha {line_no}: {e}') from e
    if group is not None: raise ValueError('bloco parallel sem end')
    if not nodes: raise ValueError('declare pelo menos um node')
    return nodes, datasets, policies, statements


def compute(op, data, args):
    if op == 'apply':
        from arandu.parallel import apply_function
        if len(args) != 2: raise ValueError('apply exige código e função')
        return apply_function(args[0], args[1], data)
    if op not in OPS or len(args) != OPS[op]: raise ValueError('operação inválida')
    if not isinstance(data,list): raise ValueError('dataset deve ser uma lista JSON')
    if op == 'mean':
        values = [row[args[0]] for row in data]
        if not values or any(type(x) not in (int,float) or not math.isfinite(x) for x in values): raise ValueError('valores numéricos finitos necessários')
        return statistics.mean(values)
    if op == 'frequency': return dict(sorted(Counter(str(row[args[0]]) for row in data).items()))
    adj = defaultdict(set)
    for edge in data:
        if not isinstance(edge,list) or len(edge)!=2 or not all(isinstance(x,str) for x in edge) or edge[0]==edge[1]: raise ValueError('arestas devem ser pares de strings')
        a,b = edge; adj[a].add(b); adj[b].add(a)
    if op == 'degree': return dict(sorted((a,len(b)) for a,b in adj.items()))
    seen, groups = set(), []
    for start in sorted(adj):
        if start in seen: continue
        stack, group = [start], []; seen.add(start)
        while stack:
            a = stack.pop(); group.append(a)
            for b in sorted(adj[a]):
                if b not in seen: seen.add(b); stack.append(b)
        groups.append(sorted(group))
    return groups


class Engine:
    def __init__(self, token, audit, timeout=3):
        self.token, self.audit, self.timeout = token, Path(audit), timeout
        self.lock = Lock()

    def event(self, **event):
        with self.lock:
            with self.audit.open('a',encoding='utf-8') as f:
                f.write(json.dumps({'timestamp':time.time(), **event},ensure_ascii=False)+'\n')

    def dispatch(self, task, dataset, nodes, allowed, index):
        label, data = dataset
        candidates = [n for n in nodes if n.zone in allowed]
        if not candidates:
            self.event(task=task.name, status='blocked', label=label)
            raise RuntimeError(f'{task.name}: nenhum nó autorizado')
        candidates = candidates[index%len(candidates):] + candidates[:index%len(candidates)]
        body = json.dumps({'op':task.op,'data':data,'args':task.args,'label':label},allow_nan=False).encode()
        for node in candidates:
            start = time.perf_counter()
            self.event(task=task.name,status='dispatch',node=node.name,zone=node.zone,label=label)
            try:
                req = Request(node.url+'/task', data=body, headers={'Content-Type':'application/json','Authorization':'Bearer '+self.token})
                with OPENER.open(req, timeout=self.timeout) as r: reply = json.load(r)
                if 'result' not in reply: raise ValueError('resposta inválida')
            except Exception as e:
                self.event(task=task.name,status='retry',node=node.name,error=type(e).__name__)
                continue
            self.event(task=task.name,status='done',node=node.name,elapsed_ms=round((time.perf_counter()-start)*1000,2))
            return reply['result']
        raise RuntimeError(f'{task.name}: todos os nós autorizados falharam')

    def run(self, file):
        file = Path(file).resolve()
        nodes, specs, policies, statements = parse(file.read_text(encoding='utf-8'))
        datasets = {n:(label,json.loads((file.parent/path).read_text(encoding='utf-8'))) for n,(label,path) in specs.items()}
        results = {}
        for kind, payload in statements:
            if kind == 'show': print(f'{payload} = {json.dumps(results[payload],ensure_ascii=False)}'); continue
            with ThreadPoolExecutor(max_workers=min(len(payload),16)) as pool:
                futures = [(t.name,pool.submit(self.dispatch,t,datasets[t.dataset],list(nodes.values()),policies[datasets[t.dataset][0]],i)) for i,t in enumerate(payload)]
                for name, future in futures: results[name] = future.result()
        return results
