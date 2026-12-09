"""AranduLang 0.2: block syntax and explicitly interpreted expressions."""
import ast
import keyword
import math
import operator
import re

BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
CMP = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}
RESERVED = {'let','set','print','fn','return','end','true','false','null'}


def name(s):
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', s) or keyword.iskeyword(s) or s in RESERVED:
        raise ValueError('identificador inválido: '+s)
    return s


def expression(s):
    if not s or len(s)>1000: raise ValueError('expressão vazia ou longa demais')
    try: tree = ast.parse(s, mode='eval').body
    except SyntaxError as e: raise ValueError('expressão inválida') from e
    allowed = (ast.Constant, ast.Name, ast.Load, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Call, ast.UAdd, ast.USub, ast.Not, ast.And, ast.Or, *BIN, *CMP)
    for n in ast.walk(tree):
        if not isinstance(n, allowed): raise ValueError('expressão não permitida: '+type(n).__name__)
        if isinstance(n, ast.Call) and (not isinstance(n.func, ast.Name) or n.keywords): raise ValueError('chamada inválida')
        if isinstance(n, ast.Constant) and type(n.value) not in (int,float,str,bool,type(None)): raise ValueError('literal inválido')
    return tree


def parse_program(source):
    if len(source)>100_000: raise ValueError('programa grande demais')
    lines = [(i,s.strip()) for i,s in enumerate(source.splitlines(),1) if s.strip() and not s.lstrip().startswith('#')]
    pos = 0
    functions = {}
    def block(depth=0, inside_fn=False, nested=False):
        nonlocal pos
        if depth>40: raise ValueError('blocos aninhados demais')
        result=[]
        while pos<len(lines):
            line,s=lines[pos]; pos+=1
            if s in ('end','else'):
                if not nested: raise ValueError(f'linha {line}: {s} inesperado')
                return result,s
            try:
                m=re.fullmatch(r'(let|set) ([A-Za-z][A-Za-z0-9_]*)\s*=\s*(.+)',s)
                if m: result.append((m[1],name(m[2]),expression(m[3]))); continue
                if s.startswith('print '): result.append(('print',expression(s[6:]))); continue
                if s.startswith('return ') and inside_fn: result.append(('return',expression(s[7:]))); continue
                if s.startswith('if ') or s.startswith('while '):
                    k,cond=s.split(' ',1); cond=expression(cond)
                    body,stop=block(depth+1,inside_fn,True); other=[]
                    if k=='if' and stop=='else': other,stop=block(depth+1,inside_fn,True)
                    if stop!='end': raise ValueError('bloco exige end')
                    result.append((k,cond,body,other)); continue
                m=re.fullmatch(r'fn ([A-Za-z][A-Za-z0-9_]*)\(([^()]*)\)',s)
                if m and depth==0:
                    n=name(m[1]); params=[name(p.strip()) for p in m[2].split(',')] if m[2].strip() else []
                    if n in functions or len(params)!=len(set(params)): raise ValueError('função ou parâmetro duplicado')
                    body,stop=block(depth+1,True,True)
                    if stop!='end': raise ValueError('função exige end')
                    functions[n]=(params,body); continue
                raise ValueError('comando inválido')
            except ValueError as e: raise ValueError(f'linha {line}: {e}') from e
        return result,None
    body,_=block()
    return body,functions


class Returned(Exception):
    def __init__(self,value): self.value=value


class Interpreter:
    def __init__(self, output=print, max_steps=100_000):
        self.output=output; self.max_steps=max_steps

    def tick(self):
        self.steps+=1
        if self.steps>self.max_steps: raise RuntimeError('limite de execução excedido')

    def checked(self,v):
        if type(v)==int and v.bit_length()>4096: raise ValueError('inteiro grande demais')
        if type(v)==float and not math.isfinite(v): raise ValueError('número não finito')
        if isinstance(v,str) and len(v)>100_000: raise ValueError('texto grande demais')
        return v

    def evaluate(self,n,env,depth):
        self.tick()
        def ev(x): return self.evaluate(x,env,depth)
        if isinstance(n,ast.Constant): return self.checked(n.value)
        if isinstance(n,ast.Name):
            literals={'true':True,'false':False,'null':None}
            if n.id in literals: return literals[n.id]
            if n.id not in env: raise ValueError('variável indefinida: '+n.id)
            return env[n.id]
        if isinstance(n,ast.BinOp):
            a,b=ev(n.left),ev(n.right)
            if isinstance(n.op,ast.Add) and type(a)==type(b)==str: return self.checked(a+b)
            if type(a) not in (int,float) or type(b) not in (int,float): raise ValueError('operação exige números')
            return self.checked(BIN[type(n.op)](a,b))
        if isinstance(n,ast.UnaryOp):
            v=ev(n.operand)
            if isinstance(n.op,ast.Not): return not v
            if type(v) not in (int,float): raise ValueError('operação exige número')
            return self.checked(-v if isinstance(n.op,ast.USub) else +v)
        if isinstance(n,ast.BoolOp):
            return all(ev(v) for v in n.values) if isinstance(n.op,ast.And) else any(ev(v) for v in n.values)
        if isinstance(n,ast.Compare):
            a=ev(n.left)
            for op,b in zip(n.ops,n.comparators):
                b=ev(b)
                if not CMP[type(op)](a,b): return False
                a=b
            return True
        if isinstance(n,ast.Call):
            if depth>=32: raise RuntimeError('limite de chamadas excedido')
            if n.func.id not in self.functions: raise ValueError('função indefinida: '+n.func.id)
            params,body=self.functions[n.func.id]
            if len(params)!=len(n.args): raise ValueError('quantidade de argumentos inválida')
            local=dict(zip(params,[ev(a) for a in n.args]))
            try: self.execute(body,local,depth+1)
            except Returned as r: return r.value
            return None
        raise ValueError('expressão não permitida')

    def execute(self,body,env,depth=0):
        for s in body:
            self.tick(); k=s[0]
            if k in ('let','set'):
                if (s[1] in env)==(k=='let'): raise ValueError('declaração/atribuição inválida: '+s[1])
                env[s[1]]=self.evaluate(s[2],env,depth)
            elif k=='print': self.output(self.evaluate(s[1],env,depth))
            elif k=='return': raise Returned(self.evaluate(s[1],env,depth))
            elif k=='if': self.execute(s[2] if self.evaluate(s[1],env,depth) else s[3],env,depth)
            elif k=='while':
                while self.evaluate(s[1],env,depth):
                    self.tick(); self.execute(s[2],env,depth)

    def run(self,source):
        body,self.functions=parse_program(source); self.steps=0; env={}
        self.execute(body,env)
        return env
