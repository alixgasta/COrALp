import pandas as pd, numpy as np, re
from scipy import stats
from statsmodels.stats.multitest import multipletests
d=pd.read_pickle('d.pkl'); A=d['A'].copy()
def lf(s):
    if not isinstance(s,str): return 'Non disponibile'
    s=s.lower()
    if 'parasit' in s or 'mycotroph' in s: return 'Parassite/micoeterotrofe'
    if 'hydro' in s or 'helophyte' in s: return 'Idrofite/elofite'
    if 'geophyte' in s: return 'Geofite'
    if 'climb' in s or 'liana' in s or 'scrambling' in s: return 'Rampicanti/lianose'
    if re.search(r'\btree\b|\bshrub\b|bamboo',s): return 'Alberi/arbusti'
    if 'subshrub' in s: return 'Suffrutici'
    if 'lithophyte' in s or 'epiphyte' in s: return 'Altro'
    if 'perennial' in s: return 'Erbacee perenni'
    if 'annual' in s or 'biennial' in s: return 'Annuali/bienni'
    return 'Altro'
A['lfc']=A.lifeform.map(lf)
def rk(r): return {'Species':'Specie','Subspecies':'Sottospecie'}.get(r,'Ibridi/notho' if ('Hybrid' in r or 'Notho' in r) else 'Altri ranghi')
A['rkc']=A.infra_rank.map(rk)
S=d['S']; dbmap={'D':'Baseflor','A':'Mediterranean Alps','B':'Falla et al.','C':'Flora endemica N Italia'}
for k in dbmap: A['src_'+k]=A.row_id.isin(set(S[S.db_id==k].row_id))
E=d['E']; Ei=E[E.row_id.notna()&E.inc].copy(); Ei.row_id=Ei.row_id.astype(int)
Ei['src']=np.where(Ei.source.str.startswith('Art_'),'Articoli WoS',Ei.source)
A['edible_noW']=A.row_id.isin(set(Ei[Ei.src!='WCFP'].row_id))
A['tox']=A.row_id.isin(set(Ei[Ei.nota_wcfp=='TOSSICA_DA_VERIFICARE'].row_id))
IA=d['IA']; A['iucn']=A.row_id.isin(set(IA.row_id)); A['iucn_api']=A.row_id.isin(set(IA[IA.assessment_id.notna()].row_id))
A['cites']=A.row_id.isin(set(d['C'][d['C'].cites_appendice.notna()].row_id))
pr={'Global':0,'Europe':1,'Mediterranean':2}
ia2=IA.assign(p=IA.scope.map(pr)).sort_values('p').drop_duplicates('row_id')
A=A.merge(ia2[['row_id','category','scope']].rename(columns={'category':'iucn_cat','scope':'iucn_scope'}),on='row_id',how='left')
A['threat_any']=A.row_id.isin(set(IA[IA.category.isin(['CR','EN','VU'])].row_id))
A=A.merge(d['EC'][['row_id','population_trend','lower_elevation_limit','upper_elevation_limit']],on='row_id',how='left')
top=A.family.value_counts().head(15).index
A['famc']=np.where(A.family.isin(top),A.family,'Altre famiglie')
W=d['W']; A['wcfp']=A.row_id.isin(set(W.row_id))
A.to_pickle('A.pkl')
res={}
def chi(var,df=A,label=None,drop=None,y='edible'):
    t=pd.crosstab(df[var],df[y])
    if drop: t=t.drop(index=[x for x in drop if x in t.index])
    c2,p,dof,exp=stats.chi2_contingency(t,correction=False)
    n=t.values.sum(); V=np.sqrt(c2/(n*(min(t.shape)-1)))
    rs=t.sum(1).values[:,None]; cs=t.sum(0).values[None,:]
    adj=(t.values-exp)/np.sqrt(exp*(1-rs/n)*(1-cs/n))
    out=pd.DataFrame({'checklist':t.sum(1),'non_edibili':t[False],'edibili':t[True]})
    out['%checklist']=100*out.checklist/out.checklist.sum(); out['%edibili']=100*out.edibili/out.edibili.sum(); out['tasso_edibilita%']=100*out.edibili/out.checklist
    out['res_adj']=adj[:,1]
    res[label or var]=dict(chi2=c2,dof=dof,p=p,V=V,n=int(n),minexp=float(exp.min()),table=out.round(2))
    return out
for y,suf in [('edible',''),('edible_noW','_noWCFP')]:
    chi('rkc',label='rango'+suf,y=y)
    chi('lfc',label='forma_crescita'+suf,drop=['Non disponibile'],y=y)
    chi('famc',label='famiglie'+suf,y=y)
def famfisher(y):
    fam=A.groupby('family').agg(n=(y,'size'),e=(y,'sum')); fam=fam[fam.n>=20].copy()
    Et=A[y].sum(); N=len(A); ps=[];ors=[]
    for f,r in fam.iterrows():
        o,p=stats.fisher_exact([[r.e,r.n-r.e],[Et-r.e,N-r.n-(Et-r.e)]]); ps.append(p); ors.append(o)
    fam['tasso%']=100*fam.e/fam.n; fam['OR']=ors; fam['p']=ps; fam['q_BH']=multipletests(ps,method='fdr_bh')[1]
    return fam.sort_values('tasso%',ascending=False).round(4)
res['fam_fisher']=famfisher('edible'); res['fam_fisher_noWCFP']=famfisher('edible_noW')
res['n_fam_lt20']=int((A.family.value_counts()<20).sum())
gen=A.groupby('genus').agg(n=('edible','size'),e=('edible','sum')); gen['tasso%']=100*gen.e/gen.n
res['generi_top']=gen.sort_values('n',ascending=False).head(20); res['generi_ed']=gen.sort_values('e',ascending=False).head(15)
for k,v in dbmap.items(): chi('src_'+k,label='fonte_'+v)
chi('iucn',label='valutata_IUCN'); chi('cites',label='CITES')
bad=(A.upper_elevation_limit<A.lower_elevation_limit); res['elev_anomalie']=A.loc[bad,['row_id','parsed_name','lower_elevation_limit','upper_elevation_limit']]
A.loc[bad,['lower_elevation_limit','upper_elevation_limit']]=np.nan
sub=A[A.iucn]; chi('threat_any',df=sub,label='minacciata_CR_EN_VU_su_valutate')
s2=sub.copy(); s2['iucn_cat2']=s2.iucn_cat.replace({'CR':'CR/EN/VU','EN':'CR/EN/VU','VU':'CR/EN/VU','NA':np.nan}); s2=s2[s2.iucn_cat2.notna()]
chi('iucn_cat2',df=s2,label='categoria_IUCN')
s3=sub[sub.population_trend.notna()]; chi('population_trend',df=s3,label='trend')
el={}
sub=sub.assign(rng=sub.upper_elevation_limit-sub.lower_elevation_limit)
for c in ['lower_elevation_limit','upper_elevation_limit','rng']:
    a=sub[sub.edible][c].dropna(); b=sub[~sub.edible][c].dropna(); u,p=stats.mannwhitneyu(a,b)
    el[c]=dict(n_e=len(a),n_ne=len(b),med_e=a.median(),med_ne=b.median(),U=u,p=p,r=1-2*u/(len(a)*len(b)))
res['elev']=el
def belt(x):
    if pd.isna(x): return None
    return '<1000 m' if x<1000 else '1000-1999 m' if x<2000 else '2000-2999 m' if x<3000 else '>=3000 m'
sub['belt']=sub.upper_elevation_limit.map(belt); chi('belt',df=sub[sub.belt.notna()],label='fascia_limite_sup')
pd.to_pickle(sub,'sub.pkl')
# Fisher on multi-label IUCN tables (level 1)
def multi(tab,col,lab,minn=20,level=lambda s:s.str.split(' - ').str[0].str.strip()):
    X=tab.copy(); X['l1']=level(X[col]); ids=X.groupby('l1').row_id.apply(set)
    base=A[A.row_id.isin(set(X.row_id))]; rows=[]
    for h,s in ids.items():
        x=base.row_id.isin(s)
        if x.sum()<minn: continue
        o,p=stats.fisher_exact(pd.crosstab(x,base.edible).values[::-1,::-1])
        rows.append(dict(classe=h,n=int(x.sum()),edibili=int((x&base.edible).sum()),pct_check=100*x.mean(),pct_ed=100*(x&base.edible).sum()/base.edible.sum(),OR=o,p=p))
    r=pd.DataFrame(rows); r['q_BH']=multipletests(r.p,method='fdr_bh')[1]
    res[lab]=r.sort_values('n',ascending=False).round(4); res[lab+'_base']=(len(base),int(base.edible.sum()))
multi(d['H'],'habitats','habitat')
tl1=pd.read_csv('threat_l1.csv') if False else None
T=d['T'].copy(); T['lv']=T.code.str.split('_').str[0]
TN={'1':'1 Sviluppo residenziale e commerciale','2':'2 Agricoltura e acquacoltura','3':'3 Energia e attività estrattive','4':'4 Trasporti e corridoi di servizio','5':'5 Uso di risorse biologiche','6':'6 Intrusioni e disturbo umano','7':'7 Modificazioni dei sistemi naturali','8':'8 Specie invasive, problematiche e geni','9':'9 Inquinamento','10':'10 Eventi geologici','11':'11 Cambiamenti climatici e eventi estremi','12':'12 Altre minacce'}
T['tl1']=T.lv.map(TN); multi(T,'tl1','minacce',level=lambda s:s)
SS=d['SS'].copy(); SN={'1':'1 Stress sugli ecosistemi','2':'2 Stress sulle specie','3':'3 Altri stress'}
SS['sl1']=SS.code.str.split('_').str[0].map(SN); multi(SS,'sl1','stress',minn=10,level=lambda s:s)
G=d['G'].copy(); multi(G,'gf','forme_IUCN',level=lambda s:s)
U=d['U'].copy(); multi(U,'use','usi_IUCN',level=lambda s:s)
# WCFP distribution: native status Italy vs France among WCFP-matched
WD=d['WD']; wd=WD[WD.area.isin(['Italia','Francia'])].pivot_table(index='row_id',columns='area',values='status',aggfunc='first')
res['wcfp_it_fr']=pd.crosstab(wd.get('Francia').fillna('assente'),wd.get('Italia').fillna('assente'))
# evidence support
nsrc=Ei.groupby('row_id').src.nunique(); res['n_fonti']=nsrc.value_counts().sort_index()
res['fonti_per_src']=Ei.groupby('src').row_id.nunique()
res['solo_una_fonte']=Ei.groupby('row_id').src.agg(lambda s: s.iloc[0] if s.nunique()==1 else None).dropna().value_counts()
res['upset']=Ei.groupby('row_id').src.agg(lambda s:'+'.join(sorted(set(s)))).value_counts()
res['ev_tot']=len(Ei); res['ev_all']=len(E); res['ev_unlinked']=int(E.row_id.isna().sum()); res['n_unlinked_names']=int(E[E.row_id.isna()].nome_fonte.nunique())
res['art']=dict(n_art_ev=int(E.source.str.startswith('Art_').sum()),inc=int((E.source.str.startswith('Art_')&E.inc).sum()))
N=len(A); Et=int(A.edible.sum())
res['counts']=dict(N=N,E=Et,E_noW=int(A.edible_noW.sum()),tox=int(A.tox.sum()),fam=A.family.nunique(),gen=A.genus.nunique(),fam_e=A[A.edible].family.nunique(),gen_e=A[A.edible].genus.nunique(),
  iucn=int(A.iucn.sum()),iucn_api=int(A.iucn_api.sum()),cites=int(A.cites.sum()),lf_na=int(A.lifeform.isna().sum()),wcfp=int(A.wcfp.sum()),
  cites_orch=int((A.cites&(A.family=='Orchidaceae')).sum()),cites_e=int((A.cites&A.edible).sum()))
res['iucn_cat_all']=IA.category.value_counts(); res['iucn_scope']=IA.groupby('scope').size()
res['iucn_cat_best']=A.iucn_cat.value_counts()
pd.to_pickle(res,'res.pkl')
for k,v in res.items():
    print('=====',k)
    if isinstance(v,dict) and 'table' in v: print({x:(round(v[x],4) if isinstance(v[x],float) else v[x]) for x in v if x!='table'}); print(v['table'].to_string())
    else: print(v)
