"""Build English vector figures using the two frozen CSVs in this directory.
Run with Python 3, reportlab, pypdfium2 and Pillow. Uses Windows Arial by default.
Set FIG_FONT_DIR to a directory containing arial.ttf and arialbd.ttf if needed.
The plotting routine does not fit, score, exclude, truncate or sort models.
Run this script on a copy for a fresh output directory or set FIG_OUTPUT.
"""
from pathlib import Path
import csv, os, math, json
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
import pypdfium2 as pdf
from statistics import fmean
D=Path(__file__).resolve().parent
target=Path(os.getenv("FIG_OUTPUT",D/'rebuilt'))
target.mkdir(exist_ok=True,parents=True)
fonts=Path(os.getenv("FIG_FONT_DIR",r'C:\Windows\Fonts'))
for name,fn in [('A','arial.ttf'),('B','arialbd.ttf')]:fm.registerFont(TTFont(name,str(fonts/fn)))
ink='#142F43';body='#314C5D';muted='#516979';blue='#255F91';teal='#006E64';orange='#B74015';grid='#CBD7DE';light='#F0F5F7'
class Art:
 def __init__(self,name,H,desc,W=510):
  self.name=name;self.W=W;self.H=H
  self.pdf=c=canvas.Canvas(str(target/(name+'.pdf')),pagesize=(W,H),invariant=1)
  c.setTitle(desc);c.setAuthor('');c.setSubject('Insect age regression from mid-infrared spectra')
  self.s=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}pt" height="{H}pt"><title>{escape(desc)}</title>']
  self.rect(0,0,W,H,'#FFFFFF')
 def rect(self,x,y,w,h,fill,stroke='none',lw=0.7):
  c=self.pdf;c.setFillColor(HexColor(fill));c.setLineWidth(lw)
  if stroke!='none':c.setStrokeColor(HexColor(stroke))
  c.rect(x,self.H-y-h,w,h,stroke=int(stroke!='none'),fill=1)
  self.s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{lw}"/>')
 def tx(self,x,y,txt,sz=10,col=ink,b=False,anc='start',maxw=None):
  t=str(txt);c=self.pdf;font='B' if b else 'A'
  l=fm.stringWidth(t,font,sz)
  if maxw:assert l<maxw,(t,l,maxw)
  xx=x-{'start':0,'end':l,'middle':l/2}[anc]
  assert xx>=-0.01 and xx+l<self.W+0.1,(t,xx,l)
  c.setFont(font,sz);c.setFillColor(HexColor(col));c.drawString(xx,self.H-y,t)
  self.s.append(f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-size="{sz}" text-anchor="{anc}" fill="{col}" font-weight="{700 if b else 400}">{escape(t)}</text>')
 def line(self,x,y,u,v,color=grid,lw=.75,dash=None):
  c=self.pdf;c.setLineWidth(lw);c.setStrokeColor(HexColor(color));c.setDash(dash or []);c.line(x,self.H-y,u,self.H-v);c.setDash([])
  ds=' '.join(map(str,dash)) if dash else 'none'
  self.s.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" stroke-width="{lw}" stroke-dasharray="{ds}"/>')
 def poly(self,pts,color):
  c=self.pdf;c.setFillColor(HexColor(color));pp=c.beginPath()
  for i,(x,y) in enumerate(pts):(pp.moveTo if i==0 else pp.lineTo)(x,self.H-y)
  pp.close();c.drawPath(pp,fill=1,stroke=0)
  self.s.append('<polygon points="'+' '.join(f'{x},{y}'for x,y in pts)+'" fill="'+color+'"/>')
 def dot(self,x,y,r,col):
  self.pdf.setFillColor(HexColor(col));self.pdf.circle(x,self.H-y,r,stroke=0,fill=1)
  self.s.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}"/>')
 def diamond(self,x,y,r,col):self.poly([(x,y-r),(x+r,y),(x,y+r),(x-r,y)],col)
 def arrow(self,x,y,u,v,col=muted):
  self.line(x,y,u,v,col,1.05);m=math.atan2(v-y,u-x)
  self.poly([(u,v)]+[(u-5.6*math.cos(m+t),v-5.6*math.sin(m+t))for t in [-.50,.50]],col)
 def save(self):
  self.pdf.showPage();self.pdf.save()
  (target/(self.name+'.svg')).write_text('\n'.join(self.s+['</svg>']),encoding='utf-8')
  doc=pdf.PdfDocument(str(target/(self.name+'.pdf')))
  for dpi in [108,600]:
   im=doc[0].render(scale=dpi/72).to_pil()
   im.save(target/(self.name+('_preview' if dpi==108 else '')+'.png'),dpi=(dpi,dpi))
  doc.close()
def workflow():
 a=Art('Fig1_Workflow',491,'Workflow for grouped age regression and unlabelled prediction')
 t=a.tx
 t(8,16,'MODEL DEVELOPMENT',10.5,ink,True)
 t(500,16,'V1.0    /    Python and R',10,muted,False,'end')
 a.line(8,24,501,24,ink,1.1)
 def node(k,y,title,sub,owner='Python',color=blue):
  x=8
  a.rect(x,y,309,48,('#EDF4FB' if color==blue else '#E6F4F0'))
  a.rect(x,y,3,48,color)
  a.dot(29,y+16,9,color);t(29,y+19.3,k,9.5,'#FFFFFF',True,'middle')
  t(46,y+19,title,11.2,ink,True,'start',205)
  t(306,y+19,owner,9.0,color,True,'end')
  t(20,y+37,sub,9.55,body,False,'start',293)
 def note(y,heading,desc,col=muted,fc='#F1F5F7',height=48):
  a.rect(338,y,163,height,fc);t(347,y+14,heading,9.6,col,True,'start',149)
  for j,z in enumerate(desc):t(347,y+27+j*11.5,z,9.0,body,False,'start',148)
 node('1',34,'Check the environment','doctor checks installed dependencies and versions.')
 note(34,'External conversion',['Convert DPT or MZZ files','to a matrix before import.'])
 a.line(419,82,419,113);a.arrow(419,113,317,113)
 node('2',95,'Read and check spectra','prepare checks IDs, units and the wavenumber axis.')
 note(129,'Native inputs',['Absorbance matrix or limited','SPA primary spectra.'],blue)
 node('3',156,'Define each observation','Resolve time units and average valid technical replicates.')
 node('4',217,'Check the grouping basis','Keep each declared group intact at every split.')
 note(207,'Stop before fitting',['If an accepted basis or required','group IDs are missing, keep the','quality report and stop fitting.'],orange,'#FFF0E9',63)
 a.arrow(317,241,337,241,orange)
 t(170,275,'Verified source or code accepted',8.5,muted,False,'start',147)
 node('5',278,'Select within training groups','Compare preprocessing and model settings within folds.','R',teal)
 note(286,'Evaluation designs',['Grouped holdout or grouped','nested cross-validation.'],teal)
 node('6',339,'Refit and evaluate','Save the selected model and report assessment errors.','R',teal)
 note(347,'Saved model',['Spectral grid, transformations,','target definition and fit.'],teal)
 a.arrow(317,363,337,363,teal)
 for y in [82,143,204,265,326]:a.arrow(161,y,161,y+12)
 a.line(8,406,402,406,ink,1.1);a.line(435,406,501,406,ink,1.1)
 t(8,423,'PREDICTION ON NEW SPECTRA',10.5,ink,True)
 a.line(419,395,419,424,teal);a.line(419,424,310,424,teal);a.arrow(310,424,310,434,teal)
 a.rect(8,434,152,49,light)
 t(17,451,'Unlabelled spectra',10.4,ink,True)
 t(17,468,'IDs, absorbance and axis',9.35,body)
 a.arrow(160,458,177,458)
 a.rect(178,434,323,49,'#E6F4F0');a.rect(178,434,3,49,teal);a.dot(198,450,9,teal)
 t(198,453.4,'7',9.5,'#FFFFFF',True,'middle')
 t(214,453,'Reload and predict',11.2,ink,True)
 t(491,453,'Python + R',9,teal,True,'end')
 t(190,471,'Check compatibility and flag outputs outside the training range.',9.4,body,False,'start',307)
 a.save()
def plot():
 def read(name):
  with (D/name).open(encoding='utf-8-sig')as fp:return list(csv.DictReader(fp))
 rr=read('Fig2_scored174.csv');dd=read('Fig2_days.csv')
 assert len(rr)==174 and len({r['observation_id']for r in rr})==174 and all(r['scored']=='True'for r in rr)
 days=[int(r['reference_day'])for r in dd];assert days==[2,11,22,23,33,44,46,57,66]
 a=Art('Fig2_Age_predictions',508,'Unadjusted predictions and mean signed errors by reconstructed reference age')
 t=a.tx
 xx=lambda i:55+49.8*(i+.5)
 yp=lambda x:54+(80-x)*2.18
 t(7,15,'A',13.5,ink,True);t(28,15,'Predicted age (days)',11.7,ink,True)
 t(501,15,'Culex pipiens    /    n = 174',10,muted,False,'end')
 a.dot(58,33,2.6,blue);t(66,36,'Prediction ≥ 0',9.8,body)
 a.diamond(152,33,3.3,orange);t(160,36,'Prediction < 0',9.8,body)
 a.line(245,33,261,33,teal,2.0);t(266,36,'Reference age',9.8,body)
 a.line(349,33,367,33,muted,1,[4,2]);t(372,36,'Development mean',9.8,body)
 for i in range(9):
  if i%2==0:a.rect(xx(i)-24.9,yp(80),49.8,yp(-40)-yp(80),'#F4F7F9')
 for y in range(-40,81,20):
  a.line(55,yp(y),503,yp(y),ink if y==0 else grid,1.0 if y==0 else .55)
  t(46,yp(y)+3.3,str(y).replace('-','−'),9.5,ink,y==0,'end')
 ave=float(rr[0]['development_mean']);a.line(55,yp(ave),503,yp(ave),muted,1.0,[4,2])
 a.line(55,yp(80),55,yp(-40),muted,.8)
 seen=[];nneg=0
 for i,day in enumerate(days):
  x=xx(i);sub=sorted([e for e in rr if int(float(e['reference_day']))==day],key=lambda e:(float(e['predicted']),e['observation_id']))
  assert len(sub)==int(dd[i]['n'])
  a.line(x-21,yp(day),x+21,yp(day),teal,1.9)
  used=[]
  for r in sub:
   p=float(r['predicted']);y=yp(p)
   assert -40<p<80
   nneg+=p<0
   size=2.85 if p<0 else 1.95
   dxs=[0]+[s*j*.3 for j in range(1,76)for s in (-1,1)]
   dx=next(z for z in dxs if abs(z)+size<24 and all((z-p0)**2+(y-p1)**2>=(size+p2+.48)**2 for p0,p1,p2 in used))
   used.append((dx,y,size));seen.append([r['observation_id'],day,p,dx])
   if p<0:a.diamond(x+dx,y,size+.2,'#FFFFFF');a.diamond(x+dx,y,size,orange)
   else:a.dot(x+dx,y,size+.27,'#FFFFFF');a.dot(x+dx,y,size,blue)
  t(x,330,str(day),10.3,ink,True,'middle')
  t(x,345,dd[i]['n'],9.7,muted,False,'middle')
  neg=dd[i]['negative'];t(x,359,neg,9.7,orange if int(neg) else muted,bool(int(neg)),'middle')
 assert len(seen)==174 and nneg==13
 t(44,330,'Day',9.6,ink,True,'end');t(44,345,'n',9.8,muted,False,'end');t(44,359,'< 0',9.7,orange,True,'end')
 t(279,375,'Reconstructed reference age (days)',10,ink,True,'middle')
 t(7,397,'B',13.5,ink,True);t(28,397,'Mean signed error (days)',11.7,ink,True)
 t(501,397,'Predicted minus reference age',9.85,muted,False,'end')
 z=452;sc=2.13
 for b in [-15,0,15]:
  ya=z-b*sc;a.line(55,ya,503,ya,ink if b==0 else grid,.9 if b==0 else .55)
  t(46,ya+3,str(b).replace('-','−'),9.5,ink,b==0,'end')
 for i,row in enumerate(dd):
  x=xx(i);bias=float(row['bias']);y=z-sc*bias
  a.rect(x-9,min(y,z),18,abs(y-z),blue if bias>=0 else teal)
  t(x,(y-4.8)if bias>0 else (y+11.2),f'{bias:+.2f}'.replace('-','−'),9.45,ink,True,'middle')
  t(x,505,days[i],9.8,ink,True,'middle')
 t(44,505,'Day',9.5,ink,True,'end')
 a.save()
 print('n =',len(seen),'negative =',nneg,'max display displacement (pt)',max(abs(s[3])for s in seen))
if __name__=='__main__':workflow();plot()
