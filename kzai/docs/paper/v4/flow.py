from more import *
from collections import Counter
A=[json.load(open('daily/'+d['date'])) for d in D[35:]]
P=[p for a in A for p in a['people']]
def flows(key):
 return np.array([sum(p['order_usd'] or 0 for p in a['people'] if p['order_source']==key) for a in A])
f=flows('reflex');g=flows('decision');eq=np.array([a['run']['crowd_equity_usd'] for a in A]); classify=lambda b:np.sign(b)*(abs(b)>eq*.01)
