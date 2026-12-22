import numpy as np,json,scipy.stats as st
D=json.load(open('BTC.sc'))['crowds'][-1]['days']; E=json.load(open('BTC'))['equity']
assert [x['date'] for x in D]==E['dates'][:-1]
r=np.diff(np.log(E['closes']));v=np.array([{'bullish':1,'bearish':-1,'neutral':0}[x['verdict']] for x in D])
