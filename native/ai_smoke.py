import json
import subprocess
import sys
from pathlib import Path

exe=str(Path(sys.argv[1]).resolve())
def call(req):
    return json.loads(subprocess.run([exe,"worker"],input=json.dumps(req),text=True,capture_output=True,check=True,timeout=5).stdout)
assert call({"op":"stats","x":[1,2,3]})=={"mean":2,"variance":2/3,"min":1,"max":3}
assert call({"op":"dot","a":[1,2],"b":[3,4]})==11
assert call({"op":"matmul","a":[[1,2],[3,4]],"b":[[5,6],[7,8]],"workers":2})==[[19,22],[43,50]]
r=call({"op":"linear_regression","x":[1,2,3],"y":[3,5,7],"predict":[4]})
assert r=={"slope":2,"intercept":1,"mse":0,"predictions":[9]}
assert call({"op":"neuron","x":[0],"weights":[1]})=={"activation":0.5}
bad=subprocess.run([exe,"worker"],input='{"op":"mean","x":[]}',text=True,capture_output=True,timeout=5)
assert bad.returncode!=0
print("6 AI smoke tests passed")
