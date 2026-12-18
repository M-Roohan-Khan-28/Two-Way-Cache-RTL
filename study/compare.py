"""Run the unmodified contract oracle on both storage policies and compare cell areas."""
from pathlib import Path
import hashlib,json,os,re,subprocess,sys
here=Path(__file__).resolve().parent
out=Path(sys.argv[1]).resolve()
out.mkdir()
lib=Path(os.environ['SKY130A'])/'libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def require(condition,reason):
    if not condition:
        raise ValueError(reason)
rtl=here.parent/'rtl/design.sv'
bench=here.parent/'tb/cache_contract_test.sv'
alt=here/'valid_only.sv'
require(sha(rtl)=='c307ebb06354fde65cf18a11e64281b0fc6e14f025770a87f3133571f2b1662e','RTL drift')
report={'inputs':{p.name:sha(p) for p in (rtl,bench,alt,lib,Path(__file__))},'commands':[]}
def run(tag,args,fault=False):
    r=subprocess.run(args,cwd=out,capture_output=True,timeout=60)
    text=(r.stdout+r.stderr).decode()
    (out/(tag+'.log')).write_text(text)
    report['commands'].append(dict(name=tag,exit=r.returncode,args=args))
    (out/'steps.json').write_text(json.dumps(report,indent=2))
    require(r.returncode==(1 if fault else 0),text[-600:])
    return text
report['yosys']=run('yosys',['yosys','-V']).strip()
report['iverilog']=run('iverilog',['iverilog','-V']).splitlines()[0]
(out/'test.sv').write_bytes(bench.read_bytes())
candidate=alt.read_text().replace('module cache_valid_only','module cache_2way')
bad=candidate.replace("valid[w][s] <= 1'b0;", "valid[w][s] <= 1'b1;")
require(candidate!=bad,'control absent')
for name,text in [('original',rtl.read_text()),('valid_only',candidate),('fault',bad)]:
    (out/(name+'.sv')).write_text(text)
    run(name+'-compile',['iverilog','-g2012','-s','cache_contract_test','-o',name,name+'.sv','test.sv'])
    log=run(name+'-test',['vvp',name],name=='fault')
    if name=='fault':
        expected='CACHE_MISMATCH asynchronous reset after population set=0 tag=0 expected_hit=0 observed_hit=1 expected_data=00 observed_data=ff'
        require(log.count('FATAL:')==1 and expected in log and 'CACHE_CONTRACT_PASS' not in log,log)
        continue
    m=re.findall(r'CACHE_CONTRACT_PASS checks=1639 writes=(\d+) resets=(\d+) seed=0x28CACE17',log)
    require(len(m)==1 and 'FATAL:' not in log,log)
    ys=f"""read_verilog -sv {name}.sv
synth -top cache_2way -noabc
dfflibmap -liberty {lib}
abc -liberty {lib}
clean
stat -liberty {lib}
write_verilog -noexpr -noattr {name}.v
"""
    (out/(name+'.ys')).write_text(ys)
    log=run(name+'-map',['yosys','-s',name+'.ys'])
    area=float(re.findall(r'Chip area for module .*?:\s+([\d.]+)',log)[-1])
    net=(out/(name+'.v')).read_text()
    cells=re.findall(r'^\s*sky130_fd_sc_hd__(\w+)\s+',net,re.M)
    require(len(cells)>96 and '$_' not in net and area>0 and
            cells.count('dfrtp_1')==(96 if name=='original' else 8) and
            cells.count('edfxtp_1')==(0 if name=='original' else 88),'incomplete mapping')
    report[name]=dict(checks=1639,writes=int(m[0][0]),resets=int(m[0][1]),area_um2=area,cells=len(cells),
                      netlist_sha256=sha(out/(name+'.v')))
    print(name,report[name])
require(report['original']['writes']==report['valid_only']['writes'] and
        report['original']['resets']==report['valid_only']['resets'],'bench drift')
(out/'results.json').write_text(json.dumps(report,indent=2))
