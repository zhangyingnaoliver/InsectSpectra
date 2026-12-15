"""Convert the two published 8AC tables for the frozen Culex case, without changing any raw spectrum.
Source: Carmichael et al., doi:10.5525/gla.researchdata.2318 (CC BY 4.0).
Time mapping: doi:10.1186/s13071-026-07776-5, Tables 1 and 2. Not a general label parser.
Run next to the original ZIP and templates/. Creates new inputs/ and identity.csv.
"""
import csv, io, json, zipfile, hashlib, collections
from pathlib import Path
import numpy as np
if not __debug__:raise RuntimeError("Run without Python optimization")
D=Path(__file__).resolve().parent
Z=D/'MIRS_Cx_pipiens_age.zip'
pins=json.loads((D/'templates/identity.json').read_text(encoding='utf8'))
def sha(b):return hashlib.sha256(b).hexdigest()
def emit(p,body):
 with p.open('x',encoding='utf-8-sig',newline='')as f:
  w=csv.writer(f);w.writerows(body)
assert sha(Z.read_bytes())==pins['zip_sha256']
ages={'R1':[1,11,22,33,44,55,66,77],'R2':[2,12,23,34,45,56,67,78],'R3':[3,13,24,35,46,57,68,79]}
windows=[(1,3),(11,13),(22,24),(33,35),(44,46),(55,57),(66,68),(77,79)]
axis=[str(i)for i in range(4000,400,-2)]
head=['spectrum_id','sample_id','observation_id','group_id','group_basis','organism','life_stage']
tables={True:[],False:[]};traces=[]
with zipfile.ZipFile(Z)as z:
 for seen,n,name,num in [(True,8,'Seen data/Culex_Females_8AC.csv',1522),(False,9,'Unseen data/Unseen_8AC.csv',194)]:
  filename='MIRS spectra raw data/'+name
  assert z.namelist().count(filename)==1
  b=z.read(filename)
  assert sha(b)==pins['members'][Path(name).name]
  rd=csv.reader(io.StringIO(b.decode('utf-8-sig'),newline=''))
  assert next(rd)==['Cat'+str(i)for i in range(1,n+1)]+axis
  count=0
  for line,s in enumerate(rd,2):
   count+=1
   assert len(s)==n+len(axis) and s[1]=='F' and s[2] in [f'AC{j}'for j in range(1,9)]
   key='Q'+sha(f'IT12-v1|{filename}|{line}'.encode())[:16].upper()
   idx=int(s[2][2:])-1
   if seen:
    group=s[0];y=ages[group][idx];use='DEV'
   else:
    assert s[0]in ('BR1','BR2') and s[3].endswith('D') and s[3][:-1].isdigit()
    group='UNSEEN'
    lo,hi=windows[idx];value=int(s[3][:-1])
    unresolved=not lo<=value<=hi
    assert unresolved==(s[0]=='BR2' and s[2]=='AC2' and s[3]=='016D' and 100<=line<=119)
    use='PREDICT_ONLY'if unresolved else 'SCORE';y=''if unresolved else value
   known=use!='PREDICT_ONLY'
   row=[key,key,key,group,'verified_source','Culex pipiens pipiens','adult']
   if known:row+=['adult emergence',y,'d']
   v=np.array(s[n:],dtype='<f8');assert np.isfinite(v).all()
   v[v==0]=0
   traces.append([key,Path(name).name,line,s[0],group,use,y,sha(v.tobytes())])
   tables[known].append((key,row,s[n:]))
  assert count==num
assert len({r[0]for r in traces})==len(traces)==1716
assert collections.Counter(r[5]for r in traces)=={'DEV':1522,'SCORE':174,'PREDICT_ONLY':20}
(D/'inputs').mkdir(exist_ok=False)
for known,t in tables.items():
 branch='labeled'if known else 'unlabeled'
 dest=D/'inputs'/branch;dest.mkdir()
 ordered=sorted(t)
 emit(dest/'spectra.csv',[['spectrum_id',*axis],*[[key,*s]for key,_,s in ordered]])
 emit(dest/'axis.csv',[['spectral_column_1based','wavenumber_cm-1'],*list(enumerate(axis,1))])
 emit(dest/('metadata.csv'if known else'collection.csv'),[head+(['time_origin','time_value','time_unit']if known else[]),*[r for _,r,_ in ordered]])
 (dest/'prepare.json').write_bytes((D/'templates'/(branch+'.json')).read_bytes())
emit(D/'identity.csv',[['observation_id','source_file','csv_line','source_code','group_id','role_proposed','age_days_proposed','spectrum_numeric_sha256'],*traces])
print('Verified 1716 source rows and 1800 columns, including 20 rows without a reference target.')
