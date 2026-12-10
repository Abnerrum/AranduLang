"""Reproducible local benchmark. Wall time includes process launch and JSON I/O."""
import argparse
import json
import platform
import random
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument("executable",type=Path)
p.add_argument("--size",type=int,default=128)
p.add_argument("--repeats",type=int,default=7)
args=p.parse_args()
if not 2<=args.size<=128 or not 3<=args.repeats<=30:p.error("size 2..128; repeats 3..30")
rng=random.Random(42)
a=[[rng.randrange(-9,10) for _ in range(args.size)] for _ in range(args.size)]
b=[[rng.randrange(-9,10) for _ in range(args.size)] for _ in range(args.size)]
expected=[[sum(a[i][k]*b[k][j] for k in range(args.size)) for j in range(args.size)] for i in range(args.size)]
with tempfile.TemporaryDirectory() as td:
    paths={}
    for workers in (1,2,4):
        f=Path(td)/f"matrix-{workers}.json"
        f.write_text(json.dumps({"op":"matmul","a":a,"b":b,"workers":workers}))
        paths[workers]=f
    def run(workers):
        t=time.perf_counter()
        r=subprocess.run([str(args.executable.resolve()),"ai",str(paths[workers])],capture_output=True,text=True,check=True,timeout=15)
        elapsed=(time.perf_counter()-t)*1000
        assert json.loads(r.stdout)==expected
        return elapsed
    for workers in paths:run(workers)
    times={w:[] for w in paths}
    for _ in range(args.repeats):
        order=list(paths);rng.shuffle(order)
        for w in order:times[w].append(run(w))
    base=statistics.median(times[1])
    results=[{"workers":w,"median_ms":round(statistics.median(v),3),"min_ms":round(min(v),3),"max_ms":round(max(v),3),"speedup_vs_1":round(base/statistics.median(v),3)} for w,v in times.items()]
    print(json.dumps({"platform":platform.platform(),"matrix_size":args.size,"repeats":args.repeats,"scope":"wall time including startup and JSON I/O","all_results_correct":True,"results":results},indent=2))
