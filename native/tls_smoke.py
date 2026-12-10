"""Integration tests for TLS 1.3, mutual authentication and explicit retry."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

exe=str(Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    def openssl(*args):
        subprocess.run(["openssl",*args],cwd=root,check=True,capture_output=True,timeout=20)
    openssl("req","-x509","-newkey","rsa:2048","-nodes","-keyout","ca.key","-out","ca.pem","-days","1","-subj","/CN=Arandu test CA","-addext","basicConstraints=critical,CA:TRUE")
    def cert(name,usage,san=""):
        openssl("req","-newkey","rsa:2048","-nodes","-keyout",name+".key","-out",name+".csr","-subj","/CN="+name)
        ext=root/(name+".ext")
        ext.write_text("basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage="+usage+"\n"+("subjectAltName="+san+"\n" if san else ""))
        openssl("x509","-req","-in",name+".csr","-CA","ca.pem","-CAkey","ca.key","-CAcreateserial","-out",name+".pem","-days","1","-extfile",ext.name)
    cert("node","serverAuth","IP:127.0.0.1")
    cert("client","clientAuth")
    openssl("req","-x509","-newkey","rsa:2048","-nodes","-keyout","rogue.key","-out","rogue.pem","-days","1","-subj","/CN=Untrusted")
    env=dict(os.environ,ARANDU_CLUSTER_TOKEN="test-only-token-0123456789",ARANDU_CLUSTER_TLS="1",ARANDU_TLS_CA=str(root/"ca.pem"))
    def config(name):return dict(env,ARANDU_TLS_CERT=str(root/(name+".pem")),ARANDU_TLS_KEY=str(root/(name+".key")))
    def free():
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));return s.getsockname()[1]
    ports=[free(),free()]
    while ports[0]==ports[1]:ports[1]=free()
    eps=[f"127.0.0.1:{p}" for p in ports]
    procs=[]
    task=root/"matrix.json";task.write_text(json.dumps({"op":"matmul","a":[[1,2],[3,4],[5,6],[7,8]],"b":[[5,6],[7,8]]}))
    expected=[[19,22],[43,50],[67,78],[91,106]]
    def call(cmd="cluster",conf=None,endpoints=None,ok=True):
        p=subprocess.run([exe,cmd,str(task),*(endpoints or eps)],env=conf or config("client"),capture_output=True,text=True,timeout=40)
        assert (p.returncode==0)==ok,(p.stdout,p.stderr)
        return json.loads(p.stdout) if ok else None
    try:
        for i,p in enumerate(ports):
            procs.append(subprocess.Popen([exe,"serve-node","127.0.0.1",str(p),f"tls-{i}"],env=config("node"),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        for p in ports:
            for i in range(100):
                try:
                    with socket.create_connection(("127.0.0.1",p),timeout=.1):pass
                    break
                except OSError:time.sleep(.05)
            else:raise AssertionError("node not ready")
        assert call()["output"]==expected
        call(conf=config("rogue"),ok=False)
        call(conf=dict(config("client"),ARANDU_TLS_CA=str(root/"rogue.pem")),ok=False)
        call(conf=dict(config("client"),ARANDU_CLUSTER_TLS="0"),ok=False)
        call(endpoints=[f"localhost:{ports[0]}",eps[1]],ok=False)
        call(conf=dict(config("client"),ARANDU_CLUSTER_TOKEN="wrong-token-01234567890123"),ok=False)
        procs[1].terminate();procs[1].wait(timeout=5)
        call(ok=False)
        result=call("cluster-retry")
        assert result["output"]==expected
        assert [n["attempts"] for n in result["nodes"]]==[1,2]
        assert [n["node"] for n in result["nodes"]]==["tls-0","tls-0"]
        print("mTLS, wrong trust/identity/token, plaintext rejection and failover passed")
    finally:
        for p in procs:
            if p.poll() is None:p.terminate()
            p.wait(timeout=5)
