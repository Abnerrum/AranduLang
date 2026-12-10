"""Native runtime smoke tests; pass path to compiled executable."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

exe = str(Path(sys.argv[1]).resolve())
with tempfile.TemporaryDirectory() as tmp:
    p = Path(tmp) / 'test.arbc'

    def run(code, functions=None, expected=None):
        p.write_text(json.dumps(dict(format='arandu-bytecode', version=1,
                                     main=code, functions=functions or {})), encoding='utf-8')
        r = subprocess.run([exe, str(p)], capture_output=True, text=True, timeout=10)
        if expected is None:
            assert r.returncode != 0, (r.stdout, r.stderr)
        else:
            assert r.returncode == 0 and r.stdout == expected, (r.stdout, r.stderr)

    run([['CONST',5],['CALL','square',1],['PRINT'],['HALT']],
        {'square':{'params':['x'],'code':[['LOAD','x'],['LOAD','x'],['BINARY','*'],['RETURN']]}}, '25\n')
    run([['CONST',-3],['CONST',2],['BINARY','//'],['PRINT'],
         ['CONST',-3],['CONST',2],['BINARY','%'],['PRINT'],['HALT']], expected='-2\n1\n')
    run([['CONST',False],['BOOL'],['SHORT','and',4],['LOAD','missing'],['PRINT'],['HALT']], expected='False\n')
    run([['CONST',3],['CONST',2],['CHAIN','<',5],['LOAD','missing'],['COMPARE','<'],['PRINT'],['HALT']], expected='False\n')
    run([['CONST',0],['LET','x'],['LOAD','x'],['CONST',3],['COMPARE','<'],['JFALSE',11],
         ['LOAD','x'],['CONST',1],['BINARY','+'],['SET','x'],['JUMP',2],['LOAD','x'],['PRINT'],['HALT']], expected='3\n')
    run([['JUMP',99]])
    run([['CONST',9223372036854775807],['CONST',1],['BINARY','+'],['HALT']])
    run([['JUMP',0]])
print('8 native tests passed')
