"""Size the pinned cache netlists, validate the cells and run the unchanged oracle."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

def require(condition, message):
    if not condition:
        raise ValueError(message)


here = Path(__file__).resolve().parent
mapped = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
out.mkdir()
record = here/'evidence/results.json'
ref = json.loads(record.read_text())
libs = Path(os.environ['SKY130A'])/'libs.ref/sky130_fd_sc_hd/lib'
corners = ('tt_025C_1v80', 'ss_100C_1v60', 'ff_n40C_1v95')
lib = {k: libs/f'sky130_fd_sc_hd__{k}.lib' for k in corners}
tt = lib[corners[0]]
report = dict(status='INCOMPLETE', hashes={}, tools={}, commands=[], variants={})


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(label, args, **env):
    try:
        p = subprocess.run(args, capture_output=True, cwd=out, timeout=120, env={**os.environ, **env})
    except subprocess.TimeoutExpired as exc:
        (out/(label+'.log')).write_bytes((exc.stdout or b'') + (exc.stderr or b''))
        raise
    raw = p.stdout + p.stderr
    (out/(label+'.log')).write_bytes(raw)
    report['commands'].append(dict(label=label, args=args, exit=p.returncode,
                                   env={k: Path(v).name for k, v in env.items()}))
    require(p.returncode == 0, label+' failed')
    return raw.decode()


def script(name, text):
    (out/(name+'.ys')).write_text(text)
    return run(name, ['yosys', '-s', name+'.ys'])


def single(pattern, text):
    values = re.findall(pattern, text, re.M)
    require(len(values) == 1, 'missing or ambiguous '+pattern)
    return values[0]


def analyze(net, corner, regs):
    label = net+'-'+corner
    log = run(label, ['sta', '-no_init', '-no_splash', '-exit', 'timing.tcl'],
              CACHE_NET=net+'.v', CACHE_LIB=str(lib[corner]))
    require(log.strip().endswith('CACHE_TIMING_COMPLETE') and not re.search(r'^(?:Error|Warning):', log, re.M),
            label+' diagnostics')
    require(f'PORTS 15 9 {regs} {2*regs}\n' in log and 'time 1ns' in log and 'capacitance 1pF' in log,
            'pin count or unit mismatch')
    row = {}
    for mode in ['max', 'min']:
        paths = {}
        for group in ['tag_hit', 'tag_data', 'stored', 'write', 'feedback']:
            section = single(rf'^BEGIN {group} {mode}\n([\s\S]*?)^END {group} {mode}$', log)
            slack = float(single(r'^\s*(-?\d+\.\d+)\s+slack \((?:MET|VIOLATED)\)', section))
            paths[group] = dict(slack_ns=slack, start=single(r'^Startpoint: (\S+)', section),
                                end=single(r'^Endpoint: (\S+)', section))
        worst = float(single(rf'^worst slack {mode} (-?\d+\.\d+)', log))
        require(worst == min(p['slack_ns'] for p in paths.values()), 'unaccounted path')
        row[mode] = dict(worst_ns=worst, paths=paths)
    for rule in ['max_capacitance', 'max_slew']:
        section = single(rf'^BEGIN {rule}\n([\s\S]*?)^END {rule}$', log)
        row[rule] = section.count('(VIOLATED)')
    row['within_limits'] = (min(row[m]['worst_ns'] for m in ['max','min']) >= 0
                            and row['max_capacitance'] == row['max_slew'] == 0)
    print(label, row['max']['worst_ns'], row['min']['worst_ns'], row['max_capacitance'], row['max_slew'], flush=True)
    return row


# These instance IDs belong only to the two SHA-256 locked mappings.
sizes = {
    'original': {296: 'nor3', 305: 'lpflow_isobufsrc', 315: 'lpflow_isobufsrc', 440: 'nor4'},
    'valid_only': {i: 'nor3' for i in range(158, 166)},
}


def measure(net):
    path = out/(net+'.v')
    log = script(net+'-model', f"""read_liberty -lib -ignore_miss_dir {tt}
read_verilog {net}.v
hierarchy -top cache_2way
check -assert
stat -liberty {tt}
design -reset
read_liberty -ignore_miss_func -ignore_miss_dir {tt}
read_verilog {net}.v
hierarchy -top cache_2way
flatten
opt_clean
write_verilog -noattr {net}-sim.v
""")
    area = float(single(r'Chip area for module .*?:\s+([\d.]+)', log))
    run(net+'-compile', ['iverilog','-g2012','-s','cache_contract_test','-o',net,net+'-sim.v','cache_contract_test.sv'])
    replay = run(net+'-test', ['vvp', net])
    marker = 'CACHE_CONTRACT_PASS checks=1639 writes=324 resets=2 seed=0x28CACE17'
    require(replay.splitlines().count(marker) == 1 and 'FATAL:' not in replay, 'oracle failed')
    row = dict(area_um2=area, marker=marker, sha256=sha(path), corners={})
    report['variants'][net] = row
    for corner in corners:
        row['corners'][corner] = analyze(net, corner, 96)
    return row


try:
    require(json.loads((mapped/'results.json').read_text()) == ref, 'map receipt drift')
    for src in [here/'cell_check.v', here/'timing.py', here/'timing.tcl', here.parent/'tb/cache_contract_test.sv',
                here/'compare.py', here.parent/'rtl/design.sv', here/'valid_only.sv', record, *lib.values()]:
        report['hashes'][src.name] = sha(src)
        if src.name in ref['inputs']:
            require(sha(src) == ref['inputs'][src.name], src.name+' drift')
        if src.name in ('cell_check.v','timing.tcl','cache_contract_test.sv'):
            (out/src.name).write_bytes(src.read_bytes())
    for name in sizes:
        src = mapped/(name+'.v')
        (out/src.name).write_bytes(src.read_bytes())
        require(sha(out/src.name) == ref[name]['netlist_sha256'], 'unexpected mapping')
    for tool, flag in [('sta','-version'), ('yosys','-V'), ('iverilog','-V')]:
        report['tools'][tool] = run(tool, [tool,flag]).splitlines()[0]
    proof = script('cells', f"""read_liberty -ignore_miss_func -ignore_miss_dir {tt}
read_verilog cell_check.v
hierarchy -top cell_check
flatten
opt_clean
check -assert
sat -verify -prove mismatch 0 -show-inputs
""")
    require('SAT proof finished - no model found: SUCCESS!' in proof, 'cell check incomplete')
    for name, changes in sizes.items():
        raw = measure(name)
        require(raw['area_um2']==ref[name]['area_um2'], 'baseline area changed')
        # Confirm the measured slow-corner driver list before making substitutions.
        slow = (out/(name+'-'+corners[1]+'.log')).read_text()
        section = slow.split('BEGIN max_capacitance\n')[1].split('END max_capacitance')[0]
        offenders = re.findall(r'^_(\d+)_/[XY]\s+.*\(VIOLATED\)',section,re.M)
        require({int(n) for n in offenders} == set(changes) and len(offenders)==len(changes),
                'unexpected overloaded drivers')
        text = (out/(name+'.v')).read_text()
        for instance, cell in changes.items():
            target = f'sky130_fd_sc_hd__{cell}_1 _{instance}_ ('
            require(text.count(target) == 1, 'instance drift')
            text = text.replace(target, f'sky130_fd_sc_hd__{cell}_2 _{instance}_ (')
        (out/(name+'-sized.v')).write_text(text)
        sized = measure(name+'-sized')
        sized['strength_1_to_2'] = changes
        require(sized['area_um2'] > raw['area_um2'], 'missing area cost')
        require(all(c['within_limits'] for c in sized['corners'].values()), 'sized design misses study target')
    report['status'] = 'SIZED_CHECKS_PASS'
finally:
    (out/'timing.json').write_text(json.dumps(report, indent=2)+'\n')
