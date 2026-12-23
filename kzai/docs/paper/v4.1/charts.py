import matplotlib.pyplot as p,numpy as np,json
from pathlib import Path
r=Path(__file__).resolve().parents[4]/'research/society-exam/results'
g=json.load(open(r/'within_groups.json'))['action']
e=json.load(open(r/'pilot_e.json'))['action']['within_groups']['edit']
t='#006762';b='#173552';o='#c35425';gr='#617681'
p.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.labelcolor':b,'text.color':b,'xtick.color':gr,'ytick.color':b,'pdf.fonttype':42})
def style(a):
 a.tick_params(length=0);a.grid(axis='x',color='#dce6e7',lw=.7);a.set_axisbelow(True);a.axvline(0,color=gr,lw=.8)
def save(f,name):
 f.tight_layout(pad=.5);f.savefig(name+'.pdf',bbox_inches='tight',pad_inches=.04)
def err(a,y,l,h,x,c):
 a.plot([l,h],[y,y],lw=1.6,color=c);a.scatter(x,y,s=32,c=c,edgecolor='white',linewidth=.7,zorder=4)
def head(a,s):a.set_title(s,loc='left',weight='bold',size=10,pad=10)
f,aa=p.subplots(1,2,figsize=(7,2.18),gridspec_kw={'width_ratios':[1.25,1]})
a,z=aa;style(a);style(z)
for y,(x,l,h) in enumerate([(15.8,10.4,21.2),(1.1,-4.6,6.8)]):err(a,y,l,h,x,[o,t][y]);a.text(h+.7,y,str(x),va='center',size=8)
a.set(yticks=[0,1],yticklabels=['Broad D','Selective E'],xlim=(-6,27),ylim=(-.55,1.53),xlabel='Excess disagreement (pp)')
head(a,'A   Change from full text')
for y,(v,c) in enumerate([(23.75,o),(17.5,t),(12.5,b)]):
 z.barh(y,v,color=c,height=.49);z.text(v+.6,y,f'{v:g}%',va='center',size=8)
z.set(yticks=[0,1,2],yticklabels=['D','E','Full'],xlim=(0,32),xlabel='Disagreeing repeats (%)');head(z,'B   Same prompt, two runs')
save(f,'trade')
f,a=p.subplots(figsize=(6.9,2.85));style(a)
data=[('A   Full vs absent biography',36.3,31.6,41.1),('B   Remove scorecard',.2,-.8,1.2),('B   Correct stop display',.4,-1.7,2.4),('C   Remove all posts',6,1.3,10.6),('C   Hide leader from readers',21.1,6.8,35.4),('C   Remove diary and memory',10.1,5.5,14.6),('C   Reset basis after removal',.1,-2.9,3.2),('D   Broad edit, all agents',13.2,9.1,17.3),('E   Selective edit, 16 agents',1.1,-4.6,6.8)]
for i,(s,x,l,h) in enumerate(data[::-1]):
 err(a,i,l,h,x,t if l>0 else gr);a.text(44,i,f'{x:.1f}',va='center',ha='right',size=8)
a.set(yticks=range(9),yticklabels=[x[0] for x in data[::-1]],xticks=range(0,41,10),xlim=(-6,45),xlabel='Excess action disagreement (percentage points)')
save(f,'forest')
f,(a,z)=p.subplots(1,2,figsize=(7,3.08),gridspec_kw={'width_ratios':[1.1,1]});style(a)
for j,(k,c) in enumerate([('full_life',b),('habits_out',o)]):
 for i,v in enumerate(list(g[k].values())[1:]):
  d=v['excess'];err(a,5-i+(.13 if not j else -.13),100*d['low'],100*d['high'],100*d['mean'],c)
 w=np.array([v['people'] for v in list(g[k].values())[1:]])
 v=np.array([v['excess_by_night'] for v in list(g[k].values())[1:]])
 x=np.average(v,axis=0,weights=w)*100;print(k,x.mean(),x.std(ddof=1)*2.262/np.sqrt(10))
a.set(yticks=range(6),yticklabels=['Whale','Speculative','Panic','Methodical','FOMO','Cautious'],xticks=[-20,0,20,40,60],xlabel='Within-group gap (pp)');head(a,'A   Full (navy) and broad (orange)')
for d,c,l in [(g['full_life']['all'],b,'Full'),(g['habits_out']['all'],o,'Broad'),(e,t,'Selective')]:
 z.plot(range(1,11),100*np.array(d['excess_by_night']),'.-',label=l,color=c,lw=1.2)
z.axhline(0,lw=.7,c=gr);z.grid(axis='y',alpha=.2);z.set(xticks=[1,3,5,7,10],xlabel='Replay night (chronological)',ylim=(-2,52));head(z,'B   Pooled gap by night (pp)');z.legend(fontsize=7,ncol=3,frameon=False,columnspacing=.6,handlelength=1,loc='upper center');save(f,'group')
