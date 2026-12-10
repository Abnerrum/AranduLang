import argparse, hmac, json, os, secrets, subprocess, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen
from arandu import __version__
from arandu.engine import Engine, compute
from arandu.language import Interpreter
from arandu.parallel import run_map


def worker(host, port, zone, token):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, value):
            body=json.dumps(value,allow_nan=False).encode()
            self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            if self.path == '/health': self.reply(200,{'status':'ok','zone':zone})
            else: self.reply(404,{'error':'not found'})
        def do_POST(self):
            if self.path != '/task': return self.reply(404,{'error':'not found'})
            if not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+token): return self.reply(401,{'error':'unauthorized'})
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=2_000_000: return self.reply(413,{'error':'payload size'})
                data=json.loads(self.rfile.read(n))
                if data['label'] not in {'public','restricted'} or (zone=='cloud' and data['label']!='public'): return self.reply(403,{'error':'policy'})
                self.reply(200,{'result':compute(data['op'],data['data'],data['args'])})
            except (ValueError,TypeError,KeyError,ArithmeticError,RuntimeError): self.reply(400,{'error':'invalid input'})
        def log_message(self,*args): pass
    ThreadingHTTPServer((host,port),Handler).serve_forever()


def demo(parallel=False):
    token=secrets.token_urlsafe(24); env=dict(os.environ,ARANDU_TOKEN=token); processes=[]
    try:
        for port, zone in [(8761,'local'),(8762,'cloud')]:
            processes.append(subprocess.Popen([sys.executable,'-m','arandu','worker','--port',str(port),'--zone',zone],env=env))
        for port in (8761,8762):
            for _ in range(60):
                if any(p.poll() is not None for p in processes): raise RuntimeError('nó não iniciou; confira portas 8761/8762')
                try:
                    with urlopen(f'http://127.0.0.1:{port}/health',timeout=.3): break
                except OSError: time.sleep(.1)
            else: raise RuntimeError('nó indisponível')
        examples = Path(__file__).resolve().parent.parent/'examples'
        if parallel: run_map(examples/'parallel.aru', token, 'audit.jsonl')
        else: Engine(token,'audit.jsonl').run(examples/'demo.aru')
        print('Auditoria: audit.jsonl')
    finally:
        for p in processes: p.terminate()
        for p in processes: p.wait()


def main():
    p=argparse.ArgumentParser(prog='arandu'); p.add_argument('--version',action='version',version='AranduLang '+__version__)
    sub=p.add_subparsers(dest='cmd',required=True)
    run=sub.add_parser('run', help='executa programas locais, distribuídos ou mistos'); run.add_argument('file'); run.add_argument('--audit',default='audit.jsonl')
    w=sub.add_parser('worker'); w.add_argument('--host',default='127.0.0.1'); w.add_argument('--port',type=int,required=True); w.add_argument('--zone',choices=['local','cloud'],required=True)
    local=sub.add_parser('exec', help='executa programa local'); local.add_argument('file')
    m=sub.add_parser('map', help='executa funções em workers'); m.add_argument('file'); m.add_argument('--audit',default='audit.jsonl')
    studio=sub.add_parser('serve'); studio.add_argument('--port',type=int,default=8080)
    compiler=sub.add_parser('compile', help='compila código local para bytecode'); compiler.add_argument('file'); compiler.add_argument('-o','--output')
    vm=sub.add_parser('vm', help='executa bytecode Arandu'); vm.add_argument('file')
    sub.add_parser('parallel-demo'); sub.add_parser('demo'); a=p.parse_args()
    if a.cmd in ('compile','vm'):
        try:
            if a.cmd=='compile':
                from arandu.compiler import compile_file
                print(compile_file(a.file,a.output))
            else:
                from arandu.vm import run_file
                run_file(a.file)
        except (ValueError,RuntimeError,ArithmeticError,OSError,TypeError,KeyError,RecursionError) as e:
            p.exit(1, f'AranduLang: {e}\n')
        return
    if a.cmd=='serve':
        from arandu.server import serve
        return serve(a.port)
    if a.cmd=='exec':
        try: Interpreter().run(Path(a.file).read_text(encoding='utf-8'))
        except (ValueError, RuntimeError, ArithmeticError, OSError, TypeError) as e: p.exit(1, f'AranduLang: {e}\n')
        return
    if a.cmd in ('demo','parallel-demo'): return demo(a.cmd=='parallel-demo')
    token=os.environ.get('ARANDU_TOKEN','')
    if a.cmd=='run':
        from arandu.unified import run
        try: run(a.file, token, a.audit)
        except (ValueError,RuntimeError,OSError,ArithmeticError,TypeError,KeyError) as e: p.exit(1, f'AranduLang: {e}\n')
        return
    if len(token)<16: p.error('defina ARANDU_TOKEN com pelo menos 16 caracteres')
    if a.cmd=='worker': worker(a.host,a.port,a.zone,token)
    elif a.cmd=='map':
        try: run_map(a.file,token,a.audit)
        except (ValueError,RuntimeError,OSError,ArithmeticError,TypeError) as e: p.exit(1, f'AranduLang: {e}\n')

if __name__=='__main__': main()
