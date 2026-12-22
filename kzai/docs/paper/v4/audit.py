from flow import *
from math import comb
h=flows('schedule'); b=g+h; F=f+b;js=np.where(y!=0)[0]
Q=np.array([[p['order_usd'] or 0 for p in a['people']] for a in A])
S=np.array([sum(p['order_usd'] or 0 for p in a['people'] if p['trigger']=='stop_loss') for a in A])
def rule(t):return np.sign(t)*(np.abs(np.round(t/eq,6))>.01)
assert np.all(rule(F)==y) and np.allclose(F,[a['run']['net_flow_usd'] for a in A])
if __name__=='__main__':
 for j in js:
  q=Q[j];print(D[j+35]['date'],*(round(float(t[j]/eq[j]*100),3) for t in [S,f,g,h,F]),sum((np.sign(F[j]-q)*(abs(F[j]-q)>.01*eq[j]))!=y[j]),sum(q>0),sum(q<0),round(max(abs(q))/sum(abs(q)),3))
 for t in [F,b,f,g,F-S,F-g,F-h]:
  yy=rule(t);print('d,u,chg,emerge,band,dir',sum(yy==-1),sum(yy==1),sum(yy!=y),sum((yy!=0)&(y==0)),sum(yy==np.sign(z)*(abs(z)>1)),sum(yy*z>0))
 print('zero',sum(F==0),'prior',sum(pr<=-3),sum((pr<=-3)&(z<=-3)),sum((pr<=-3)&(z<0)))
 for t in [f,g,h,F]: print('corr',np.corrcoef(t/eq,z)[0,1],np.corrcoef(t/eq,pr)[0,1])
 print('stats', np.mean(sim),np.std(sim),np.percentile(sim,[2.5,50,97.5]),sum(z[y!=0]<0),sum(abs(z)>1))
 print('concentration',sum(abs(S)),sum(abs(Q[Q<0])),sum(sum(Q!=0)),sum(np.sign((Q>0).sum(1)-(Q<0).sum(1))[js]!=y[js]))
 print('dates',[(d['date'],d['next_move_pct']) for d in D[35:] if d['hit']!=None])
 print('hash');import hashlib;print(hashlib.sha256(b''.join(open('daily/'+d['date'],'rb').read() for d in D[35:])).hexdigest())
