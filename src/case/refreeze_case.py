"""Freeze the approved protocol on the rebuilt inputs. Only the path and run receipt hash are rebound."""
from pathlib import Path
import sys,hashlib,json
if not __debug__:raise RuntimeError('Run without optimization')
D=Path(__file__).resolve().parent
def sha(fp):return hashlib.sha256(fp.read_bytes()).hexdigest()
def js(p):return json.loads(p.read_text('utf-8-sig'))
src=D/'prepared/labeled'
m=src/'run_manifest.json'
for name,digest in js(m)['outputs_sha256'].items():assert sha(src/name)==digest
cfg=js(D/'templates/route_A.json')
cfg['u2_run']='prepared/labeled'
cfg['u2_manifest_sha256']=sha(m)
file=D/'route_A.rebound.json'
with file.open('x',encoding='utf8')as f:f.write(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n')
sys.path.insert(0,str(D.parent/'v1/app'))
import insect_spectra.freeze as engine
assert Path(engine.__file__).resolve()==D.parent/'v1/app/insect_spectra/freeze.py'
engine.freeze(file,D/'frozen')
print('Freeze only, no fitting or selection.')
