"""Local educational studio: no filesystem or network commands from submitted code."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from arandu import __version__
from arandu.language import Interpreter

MAX_BODY=65536

def execute(source):
    if not isinstance(source,str) or len(source)>20000: raise ValueError('código inválido ou grande demais')
    out=[]; size=0
    def emit(value):
        nonlocal size
        text=str(value); size+=len(text)+1
        if size>32000: raise RuntimeError('limite de saída excedido')
        out.append(text)
    Interpreter(output=emit,max_steps=20000).run(source)
    return out

def make_server(port=8080):
    page=Path(__file__).with_name('studio.html').read_bytes()
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup(); self.connection.settimeout(5)
        def send(self,status,body,kind='application/json; charset=utf-8'):
            if not isinstance(body,bytes): body=json.dumps(body,ensure_ascii=False).encode()
            self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"); self.end_headers(); self.wfile.write(body)
        def trusted(self):
            p=self.server.server_port; hosts={f'127.0.0.1:{p}',f'localhost:{p}'}; host=self.headers.get('Host')
            return host in hosts and self.headers.get('Origin') in (None,'http://'+host)
        def do_GET(self):
            if not self.trusted(): return self.send(403,{'error':'host/origem não permitidos'})
            if self.path=='/': return self.send(200,page,'text/html; charset=utf-8')
            if self.path=='/health': return self.send(200,{'status':'ok','version':__version__})
            self.send(404,{'error':'rota desconhecida'})
        def do_POST(self):
            if not self.trusted() or self.headers.get('X-Arandu-Studio')!='1': return self.send(403,{'error':'requisição não permitida'})
            if self.path!='/api/run': return self.send(404,{'error':'rota desconhecida'})
            if self.headers.get_content_type()!='application/json': return self.send(415,{'error':'use application/json'})
            try: n=int(self.headers.get('Content-Length','0'))
            except ValueError: return self.send(400,{'error':'tamanho inválido'})
            if not 0<n<=MAX_BODY: return self.send(413,{'error':'tamanho inválido'})
            try:
                body=json.loads(self.rfile.read(n)); output=execute(body['code']); self.send(200,{'ok':True,'output':output})
            except (ValueError,KeyError,TypeError,ArithmeticError,RuntimeError) as e: self.send(400,{'ok':False,'error':str(e)[:500]})
        def log_message(self,*args): pass
    return HTTPServer(('127.0.0.1',port),Handler)

def serve(port=8080):
    with make_server(port) as server:
        print(f'Arandu Studio: http://127.0.0.1:{server.server_port}',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
