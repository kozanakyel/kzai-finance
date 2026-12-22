from audit import *
import math
assert len(P)==1634 and len(js)==9
assert all(rule(F-S)[w]==0) and sum(rule(F-S)!=y)==5
assert all(rule(b)[w]==0) and sum(rule(b)!=y)==6
assert np.isclose(abs(S.sum())/abs(Q[Q<0].sum()),.838738,atol=1e-6)
assert np.allclose([a['run']['flow_ratio'] for a in A],F/eq,atol=.00000051)
assert [a['run']['verdict'] for a in A]==[d['verdict'] for d in D[35:]]
for j in js:
 print(D[j+35]['date'],'flow, stops, residual, next (%)',np.round([F[j]/eq[j]*100,S[j]/eq[j]*100,(F-S)[j]/eq[j]*100,z[j]],4))
print('Pivotal', [int(sum(np.sign(F[j]-Q[j])*(abs(np.round((F[j]-Q[j])/eq[j],6))>.01)!=y[j])) for j in js])
for cutoff in (0,2,3,5):
 bad=z<=-cutoff
 print('Loss threshold',cutoff,'caught',sum(w&bad),'of',sum(bad))
for t in [.005,.01,.015,.02]:
 yy=np.sign(F)*(abs(np.round(F/eq,6))>t)
 print('Margin, down, up, sign hits, band hits',t,sum(yy<0),sum(yy>0),sum(yy*z>0),sum(yy==np.sign(z)*(abs(z)>1)))
for zz in [z,np.array([d['next_move_pct'] for d in D[35:]])]:
 print('Band score, neutral',sum(y==np.sign(zz)*(abs(zz)>1)),sum(abs(zz)<=1))
print('McNemar',st.binomtest(5,8).pvalue)
for a,n in [(6,9),(4,5),(2,11)]:print(a,n,st.binomtest(a,n).proportion_ci(method='wilson'))
sums=x[idx].sum(axis=1)
assert np.isclose(sums.var(),4*39/42*x.var())
assert np.isclose(sums.mean(),4*x.mean())
obs=x[u].sum()
for mask in [np.ones(len(idx),bool),(np.diff(idx,axis=1)>1).all(1),((pr<0)[idx].sum(1)==1),((idx<23).sum(1)==1)]:
 print('Calendar',sum(sums[mask]>=obs-1e-10),sum(mask))
print('Rotations',sum(x@np.roll(u,m)>=obs-1e-10 for m in range(43)))
print('Mean, sd, obs log',sums.mean(),sums.std(),obs)
print('Hold, Up, constant, delay',np.expm1(x.sum()),np.expm1(obs),np.prod(1+4/43*z/100)-1,np.expm1(x[np.where(u)[0]+1].sum()))
print('Calendar range',np.percentile(sim,[2.5,50,97.5]))
print('Costs',[np.exp(obs)*(1-c)**8-1 for c in [.001,.0025]])
print('Persistence',sum(pr<=-3),sum((pr<=-3)&(z<=-3)))
