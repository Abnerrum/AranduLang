"""AranduLang: native syntax and explicitly interpreted expressions."""
from arandu.syntax import expression
import math
import operator
import re

BIN = {'+':operator.add,'-':operator.sub,'*':operator.mul,'/':operator.truediv,'//':operator.floordiv,'%':operator.mod}
CMP = {'==':operator.eq,'!=':operator.ne,'<':operator.lt,'<=':operator.le,'>':operator.gt,'>=':operator.ge}
RESERVED = set('let set print fn return end true false null if else while and or not'.split())


def name(s):
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', s) or s in RESERVED:
        raise ValueError('identificador inválido: '+s)
    return s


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
        kind=n[0]
        if kind=='literal': return self.checked(n[1])
        if kind=='name':
            if n[1] not in env: raise ValueError('variável indefinida: '+n[1])
            return env[n[1]]
        if kind=='binary':
            op=n[1]; a=ev(n[2])
            if op=='and': return bool(a) and bool(ev(n[3]))
            if op=='or': return bool(a) or bool(ev(n[3]))
            b=ev(n[3])
            if op=='+' and type(a)==type(b)==str: return self.checked(a+b)
            if type(a) not in (int,float) or type(b) not in (int,float): raise ValueError('operação exige números')
            return self.checked(BIN[op](a,b))
        if kind=='unary':
            v=ev(n[2]); op=n[1]
            if op=='not': return not v
            if type(v) not in (int,float): raise ValueError('operação exige número')
            return self.checked(-v if op=='-' else +v)
        if kind=='compare':
            a=ev(n[1])
            for op,expr in n[2]:
                b=ev(expr)
                if not CMP[op](a,b): return False
                a=b
            return True
        if kind=='call':
            if depth>=32: raise RuntimeError('limite de chamadas excedido')
            if n[1] not in self.functions: raise ValueError('função indefinida: '+n[1])
            params,body=self.functions[n[1]]
            if len(params)!=len(n[2]): raise ValueError('quantidade de argumentos inválida')
            local=dict(zip(params,[ev(a) for a in n[2]]))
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
