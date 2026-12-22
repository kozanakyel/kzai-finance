from calc import *
from itertools import combinations
x=r[35:];y=v[35:];z=100*np.expm1(x);u=y==1;w=y==-1;pr=100*np.expm1(r[34:-1])
idx=np.array(list(combinations(range(43),4)));sim=np.expm1(x[idx].sum(1))*100
