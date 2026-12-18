"""Check that a wrong input on one replacement cell fails the SAT comparison."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

here = Path(__file__).resolve().parent
out = Path(sys.argv[1]).resolve()
out.mkdir()
lib = Path(os.environ['SKY130A'])/'libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib'
ref = json.loads((here/'evidence/results.json').read_text())
if hashlib.sha256(lib.read_bytes()).hexdigest() != ref['inputs'][lib.name]:
    raise ValueError('unexpected TT library')
src = (here/'cell_check.v').read_text()
target = 'n3b(.A(a),.B(b),.C(c),.Y(n32))'
if src.count(target) != 1:
    raise ValueError('changed control site')
results = {}
for mode, text in [('good', src), ('wrong', src.replace(target, target.replace('.C(c)', '.C(d)')))]:
    (out/(mode+'.v')).write_text(text)
    script = f"""read_liberty -ignore_miss_func -ignore_miss_dir {lib}
read_verilog {mode}.v
hierarchy -top cell_check
flatten
opt_clean
check -assert
sat -verify -prove mismatch 0 -show-inputs
"""
    (out/(mode+'.ys')).write_text(script)
    p = subprocess.run(['yosys','-s',mode+'.ys'], cwd=out, capture_output=True, timeout=30)
    raw = p.stdout+p.stderr
    (out/(mode+'.log')).write_bytes(raw)
    results[mode] = dict(exit=p.returncode, input_sha256=hashlib.sha256(text.encode()).hexdigest())
    (out/'control.json').write_text(json.dumps(results,indent=2)+'\n')
    print(mode, p.returncode)
    if mode == 'good':
        if p.returncode or b'SAT proof finished - no model found: SUCCESS!' not in raw:
            raise ValueError('positive control failed')
    elif (p.returncode != 1 or raw.count(b'ERROR:') != 1
          or b'ERROR: Called with -verify and proof did fail!' not in raw):
        raise ValueError('wrong input did not produce the intended proof failure')
