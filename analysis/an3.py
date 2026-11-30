import pandas as pd, numpy as np
from scipy import stats
from statsmodels.stats.multitest import multipletests
d=pd.read_pickle('d.pkl'); A=pd.read_pickle('A.pkl')
C=d['C']; print(C.columns.tolist())
app=set(C[C.cites_appendice.notna()].row_id)
A['cites_app']=A.row_id.isin(app)
t=pd.crosstab(A.cites_app,A.edible); c2,p,_,_=stats.chi2_contingency(t,correction=False)
print(t, 'chi2',c2,'p',p,'V',np.sqrt(c2/len(A)))
print('tasso', t.loc[True,True]/t.loc[True].sum(), t.loc[False,True]/t.loc[False].sum())
print('orch edible app',((A.cites_app)&A.edible&(A.family=='Orchidaceae')).sum(), 'orch edible tot',(A.edible&(A.family=='Orchidaceae')).sum())
# D4 check
sub=A[A.iucn]; s2=sub[sub.iucn_cat!='NA']
print(pd.crosstab(s2.iucn_cat,s2.edible,margins=True))
print('DD in valutati', pd.crosstab(sub.iucn_cat=='DD',sub.edible))
# threatened comparison excluding DD/NA
ss=sub[~sub.iucn_cat.isin(['DD','NA'])]
# threat_any excludes taxa w/ any DD? compute
t=pd.crosstab(ss.threat_any,ss.edible); c2,p,_,_=stats.chi2_contingency(t,correction=False); print(t,c2,p)
# DD anywhere
IA=d['IA']; dd=set(IA[IA.category.isin(['DD','NA'])].row_id)
ss2=sub[~(sub.row_id.isin(dd)&~sub.threat_any)]
t=pd.crosstab(ss2.threat_any,ss2.edible); c2,p,_,_=stats.chi2_contingency(t,correction=False); print('excl DD/NA-only',t,c2,p)
# threat subcodes
T=d['T'].copy(); print(T.columns.tolist())
base=A[A.row_id.isin(set(T.row_id))]
rows=[]
for lab,pat in [('5','^5_'),('5.1','^5_1'),('5.2','^5_2'),('5.2.1','^5_2_1'),('5.3','^5_3'),('5.4','^5_4')]:
    s=set(T[T.code.str.match(pat)].row_id); x=base.row_id.isin(s)
    if x.sum()==0: continue
    o,p=stats.fisher_exact(pd.crosstab(x,base.edible).values[::-1,::-1])
    rows.append(dict(c=lab,n=x.sum(),ne=(x&base.edible).sum(),pe=100*(x&base.edible).sum()/base.edible.sum(),pn=100*(x&~base.edible).sum()/(~base.edible).sum(),OR=o,p=p))
print(pd.DataFrame(rows).round(4), len(base), base.edible.sum())
# Ongoing only
To=T[T.timing=='Ongoing']; base2=A[A.row_id.isin(set(To.row_id))]
for lab,pat in [('5','^5_'),('5.2','^5_2'),('7','^7_')]:
    s=set(To[To.code.str.match(pat)].row_id); x=base2.row_id.isin(s)
    o,p=stats.fisher_exact(pd.crosstab(x,base2.edible).values[::-1,::-1]); print('ongoing',lab,x.sum(),o,p,len(base2))
# tox
E=d['E']; print(E[E.nota_wcfp.notna()].groupby(['nota_wcfp','source']).size())
print('tox',A.tox.sum())
W=d['W']; print('wcfp tossica flag',W.uso_tossica.sum() if 'uso_tossica' in W else W.columns.tolist()[:20])
# endemics
x=A.src_C; print('endem',x.sum(),(x&A.edible).sum())
