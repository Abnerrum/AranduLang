"""Native expression lexer and recursive precedence parser. No Python AST."""
import re, json
from dataclasses import dataclass

@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    column: int

PATTERN = re.compile(r'(?P<space>\s+)|(?P<number>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|(?P<string>"(?:[^"\\\n]|\\.)*")|(?P<name>[A-Za-z][A-Za-z0-9_]*)|(?P<op>==|!=|<=|>=|//|[+*/%<>() ,\-])')

def tokenize(source):
    if not source or len(source)>1000: raise ValueError('expressão vazia ou longa demais')
    tokens=[]; pos=0
    while pos<len(source):
        m=PATTERN.match(source,pos)
        if not m: raise ValueError(f'coluna {pos+1}: símbolo inválido')
        if m.lastgroup!='space': tokens.append(Token(m.lastgroup,m.group(),pos+1))
        pos=m.end()
    tokens.append(Token('eof','',pos+1))
    return tokens

class Parser:
    def __init__(self,source): self.tokens=tokenize(source); self.i=0; self.depth=0
    def peek(self): return self.tokens[self.i]
    def take(self): t=self.peek(); self.i+=1; return t
    def accept(self,v):
        if self.peek().value==v: self.take(); return True
        return False
    def require(self,v):
        if not self.accept(v): raise ValueError(f'coluna {self.peek().column}: esperado {v}')
    def parse(self):
        n=self.expr(0)
        if self.peek().kind!='eof': raise ValueError(f'coluna {self.peek().column}: token inesperado')
        return n
    def expr(self,level):
        self.depth+=1
        if self.depth>40: raise ValueError('expressão aninhada demais')
        try: return self._expr(level)
        finally: self.depth-=1
    def _expr(self,level):
        if level==7: return self.atom()
        if level==2 and self.accept('not'): return ('unary','not',self.expr(2))
        if level==6 and self.peek().value in ('+','-'):
            return ('unary',self.take().value,self.expr(6))
        n=self.expr(level+1)
        ops={0:('or',),1:('and',),3:('==','!=','<','<=','>','>='),4:('+','-'),5:('*','/','//','%')}.get(level,())
        if level==3:
            comparisons=[]
            while self.peek().value in ops: comparisons.append((self.take().value,self.expr(level+1)))
            return ('compare',n,comparisons) if comparisons else n
        while self.peek().value in ops: n=('binary',self.take().value,n,self.expr(level+1))
        return n
    def atom(self):
        t=self.peek()
        if t.kind=='eof': raise ValueError('expressão incompleta')
        self.take()
        if t.kind=='number': return ('literal',float(t.value) if any(x in t.value for x in '.eE') else int(t.value))
        if t.kind=='string': return ('literal',json.loads(t.value))
        if t.value in ('true','false','null'): return ('literal',{'true':True,'false':False,'null':None}[t.value])
        if t.value=='(':
            n=self.expr(0); self.require(')'); return n
        if t.kind=='name' and t.value not in ('and','or','not','let','set','fn','if','else','while','return','print','end'):
            if not self.accept('('): return ('name',t.value)
            args=[]
            if not self.accept(')'):
                args.append(self.expr(0))
                while self.accept(','): args.append(self.expr(0))
                self.require(')')
            return ('call',t.value,args)
        raise ValueError(f'coluna {t.column}: expressão inválida')

def expression(source): return Parser(source).parse()
