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
    def run(*args, env=None, ok=True):
        r=subprocess.run([exe,*map(str,args)],capture_output=True,text=True,env=env,timeout=30)
        if ok:
            assert r.returncode==0,(args,r.stderr)
        else:
            assert r.returncode!=0,(args,r.stdout)
        return r.stdout
    def ai(req):
        f=root/"request.json";f.write_text(json.dumps(req))
        return json.loads(run("ai",f))
    x=[[0,0],[0,1],[1,0],[1,1]];y=[0,1,1,0]
    train=ai({"op":"train_mlp","x":x,"y":y,"epochs":5000,"hidden":4,"lr":1})
    assert train["loss"]<0.15 and train["loss"]<train["initial_loss"] and train["training_accuracy"]==1,train
    pred=ai({"op":"predict_mlp","model":train["model"],"x":x})
    assert [int(p>=.5) for p in pred]==y
    print("MLP: XOR training and model roundtrip passed",train["loss"])
    registry=root/"registry";store=root/"store"
    def pkg(name, deps, source):
        p=registry/name/"1.0.0";p.mkdir(parents=True)
        (p/"manifest.json").write_text(json.dumps({"name":name,"version":"1.0.0","dependencies":deps}))
        (p/"main.aru").write_text(source)
    pkg("base",{},"print 7\n")
    pkg("demo",{"base":"1.0.0"},"print 42\n")
    run("pkg","install",registry,store,"demo","1.0.0")
    assert run("pkg","list",store).splitlines()==["base@1.0.0","demo@1.0.0"]
    assert run("pkg","run",store,"demo","1.0.0").strip()=="42"
    assert "(0 new)" in run("pkg","install",registry,store,"demo","1.0.0")
    run("pkg","remove",store,"base","1.0.0",ok=False)
    pkg("cycle",{"cycle":"1.0.0"},"print 1")
    run("pkg","install",registry,store,"cycle","1.0.0",ok=False)
    pkg("missing",{"unknown":"1.0.0"},"print 1")
    run("pkg","install",registry,store,"missing","1.0.0",ok=False)
    run("pkg","remove",store,"demo","1.0.0");run("pkg","remove",store,"base","1.0.0")
    assert not run("pkg","list",store).strip()
    print("Package: install, exact dependencies, cycle, run, list and remove passed")
    def free_port():
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));return s.getsockname()[1]
    ports=[free_port(),free_port()]
    while ports[0]==ports[1]:ports[1]=free_port()
    endpoints=[f"127.0.0.1:{p}" for p in ports]
    env=dict(os.environ,ARANDU_CLUSTER_TOKEN="test-only-token-0123456789")
    workers=[]
    try:
        for i,p in enumerate(ports):
            workers.append(subprocess.Popen([exe,"serve-node","127.0.0.1",str(p),f"node-{i}"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE))
        for p in ports:
            for attempt in range(100):
                try:
                    with socket.create_connection(("127.0.0.1",p),timeout=.1):pass
                    break
                except OSError:time.sleep(.05)
            else:raise AssertionError("worker not ready")
        task=root/"matrix.json";task.write_text(json.dumps({"op":"matmul","a":[[1,2],[3,4],[5,6],[7,8]],"b":[[5,6],[7,8]]}))
        result=json.loads(run("cluster",task,*endpoints,env=env))
        assert result["output"]==[[19,22],[43,50],[67,78],[91,106]]
        assert result["nodes"]==[{"node":"node-0","rows":2},{"node":"node-1","rows":2}]
        run("cluster",task,*endpoints,env=dict(env,ARANDU_CLUSTER_TOKEN="wrong-token-01234567890123"),ok=False)
        workers[1].terminate();workers[1].wait(timeout=5)
        run("cluster",task,*endpoints,env=env,ok=False)
        print("Cluster: two TCP worker processes, authentication and failure handling passed")
    finally:
        for w in workers:
            if w.poll() is None:w.terminate()
            w.wait(timeout=5)
