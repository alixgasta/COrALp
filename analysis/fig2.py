import pandas as pd, numpy as np, matplotlib, seaborn as sns
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
r=pd.read_pickle('res.pkl'); A=pd.read_pickle('A.pkl'); d=pd.read_pickle('d.pkl'); sub=pd.read_pickle('sub.pkl')
OUT='fig/'
_V=sns.color_palette('viridis',10)
G1,O1,GR,TX,TX2=sns.desaturate(_V[1],.75),sns.desaturate(_V[6],.75),'#d6d6d6','#1f1f1f','#5c5c5c'
YE=sns.desaturate(_V[9],.75)
VIR=['#440154','#414487','#2A788E','#22A884','#7AD151','#FDE725']
sns.set_theme(style='whitegrid',context='paper',font='Liberation Sans',rc={'axes.edgecolor':'#cccccc','axes.linewidth':0.8,'grid.color':'#d9d9d9','grid.linewidth':0.6,'axes.labelcolor':TX,'xtick.color':TX,'ytick.color':TX,'axes.titleweight':'bold','axes.titlesize':12,'axes.labelsize':9.5,'font.size':9})
from matplotlib.colors import to_rgb
def _mix(c,w): c=np.array(to_rgb(c)); return tuple(c*(1-w)+w)
SEQ=plt.get_cmap('YlGnBu')
DIV=LinearSegmentedColormap.from_list('div',['#6b4c9a','#c9bde0','#ffffff','#bfe6a8','#3fb68f'])
it=lambda x,n=1: f'{x:.{n}f}'.replace('.',',')
def fmtp(p): return 'p < 0,001' if p<0.001 else f'p = {it(p,3)}'
def sub_t(R): return f"χ² = {it(R['chi2'])}; gl = {R['dof']}; {fmtp(R['p'])}; V di Cramér = {it(R['V'],2)}"
def save(fig,name): fig.savefig(OUT+name,dpi=300,bbox_inches='tight'); plt.close(fig)
NE=f"{int(A.edible.sum()):,}".replace(',','.'); NN=f"{len(A):,}".replace(',','.')
def grouped(key,fname,title,order=None,legloc='lower right'):
    R=r[key]; t=R['table'].copy()
    t=t.loc[[o for o in order if o in t.index]] if order else t.sort_values('%checklist',ascending=False)
    L=pd.concat([pd.DataFrame({'cl':t.index,'v':t['%checklist'],'g':f'Checklist completa (n = {R["n"]:,})'.replace(',','.')}),
                 pd.DataFrame({'cl':t.index,'v':t['%edibili'],'g':f'Sottoinsieme alimurgico (n = {int(t.edibili.sum()):,})'.replace(',','.')})])
    fig,ax=plt.subplots(figsize=(6.3,0.45*len(t)+1.4))
    sns.barplot(data=L,y='cl',x='v',hue='g',palette=[G1,O1],ax=ax,width=0.78,gap=0.08,saturation=1)
    for c in ax.containers: ax.bar_label(c,labels=[it(v.get_width()) for v in c],padding=2,fontsize=6.8,color=TX2)
    ax.set_ylabel(''); ax.set_xlabel('% dei record'); ax.grid(axis='y',visible=False)
    ax.legend(title='',frameon=False,loc=legloc,fontsize=7.5)
    ax.set_title(title,loc='center'); ax.text(0.5,1.005,sub_t(R),transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center',va='bottom')
    ax.set_title(title+'\n',loc='center'); save(fig,fname)
grouped('rango','Fig03_rango.png','Rango tassonomico',order=['Specie','Sottospecie','Ibridi/notho','Altri ranghi'])
grouped('forma_crescita','Fig06_forme_crescita.png','Forma di crescita (WCVP, classi aggregate)')
t=r['famiglie']['table']; order=list(t.drop('Altre famiglie').sort_values('%checklist',ascending=False).index)+['Altre famiglie']
grouped('famiglie','Fig04_famiglie.png','Composizione per famiglia (15 famiglie più ricche)',order=order,legloc='center right')
grouped('categoria_IUCN','Fig12_categorie_IUCN.png','Categoria IUCN (taxa con conservation assessment)',order=['LC','NT','DD','CR/EN/VU'])
grouped('fascia_limite_sup','Fig10_fasce_altitudinali.png','Limite altitudinale superiore (IUCN)',order=['<1000 m','1000-1999 m','2000-2999 m','>=3000 m'])

# Fig02 fonti: record per fonte + esclusivi
fs=r['fonti_per_src'].sort_values(ascending=False); so=r['solo_una_fonte'].reindex(fs.index).fillna(0)
fig,ax=plt.subplots(figsize=(6.3,3.2)); y=np.arange(len(fs))
ax.barh(y,fs.values,color=G1,height=0.6,label='Record supportati dalla fonte')
ax.barh(y,so.values,color=O1,height=0.6,label='di cui supportati solo da questa fonte')
for i,(a,b) in enumerate(zip(fs.values,so.values)):
    ax.text(a+15,i,f'{a:,}'.replace(',','.'),va='center',fontsize=7.5,color=TX2)
    if b>100: ax.text(b-12,i,f'{int(b)}',va='center',ha='right',fontsize=7,color='white')
ax.set_yticks(y); ax.set_yticklabels(fs.index); ax.invert_yaxis(); ax.set_xlabel('Numero di record della checklist')
ax.legend(frameon=False,fontsize=7.5,loc='lower right'); ax.grid(axis='y',visible=False)
ax.set_title('Record edibili per fonte di edibilità\n',loc='center'); ax.text(0.5,1.005,f'Totale record edibili = {NE} su {NN}',transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center')
save(fig,'Fig02_supporto_fonti.png')

# Fig02b heatmap co-occorrenza fonti
E=d['E']; Ei=E[E.row_id.notna()&E.inc].copy(); Ei['src']=np.where(Ei.source.str.startswith('Art_'),'Articoli WoS',Ei.source)
M=pd.crosstab(Ei.row_id,Ei.src).clip(upper=1); M=M[fs.index]; Co=M.T.dot(M)
P=Co.div(np.diag(Co),axis=0)*100
fig,ax=plt.subplots(figsize=(5.6,4.4))
sns.heatmap(P,annot=Co.values,fmt='d',cmap=SEQ,vmin=0,vmax=100,linewidths=0.5,linecolor='white',cbar_kws={'label':'% dei record della fonte di riga'},annot_kws={'fontsize':7.5},ax=ax)
ax.set_xlabel(''); ax.set_ylabel(''); ax.set_title('Sovrapposizione tra fonti di edibilità\n',loc='center')
ax.text(0.5,1.01,'numeri = record in comune; colore = % rispetto alla fonte di riga',transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center')
plt.yticks(rotation=0); plt.xticks(rotation=30,ha='right'); save(fig,'Fig03b_heatmap_sovrapposizione_fonti.png')

# Fig05 tasso edibilita famiglie (lollipop OR)
fam=r['fam_fisher'].sort_values('tasso%'); tot=100*A.edible.mean()
fig,ax=plt.subplots(figsize=(6.3,9.4)); y=np.arange(len(fam))
col=[O1 if (q<0.05 and o>1) else G1 if (q<0.05 and o<1) else YE for q,o in zip(fam.q_BH,fam.OR)]
ax.hlines(y,0,fam['tasso%'],color=col,lw=2); ax.scatter(fam['tasso%'],y,color=col,s=30,zorder=3,edgecolor='#555555',linewidth=0.5)
for i,(v,n) in enumerate(zip(fam['tasso%'],fam.n)): ax.text(v+1.2,i,f'{it(v)} (n={n})',va='center',fontsize=6.5,color=TX2)
ax.axvline(tot,color=TX2,ls='--',lw=0.8); ax.text(tot+0.5,len(fam)-0.2,f'media checklist {it(tot)}%',fontsize=7,color=TX2,va='bottom')
ax.set_yticks(y); ax.set_yticklabels(fam.index,fontsize=7.5); ax.set_xlim(0,100); ax.set_xlabel('Tasso di edibilità (% record edibili)')
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([],[],color=O1,marker='o',lw=2,label='sovrarappresentata (q < 0,05)'),Line2D([],[],color=G1,marker='o',lw=2,label='sottorappresentata (q < 0,05)'),Line2D([],[],color=YE,marker='o',markeredgecolor='#555555',lw=2,label='non significativa')],frameon=False,fontsize=7.5,loc='lower right')
ax.grid(axis='y',visible=False)
ax.set_title('Tasso di edibilità per famiglia (famiglie con ≥ 20 record)\n',loc='center'); ax.text(0.5,1.003,'test esatto di Fisher, correzione di Benjamini-Hochberg',transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center')
save(fig,'Fig05_edibilita_famiglie.png')

# Fig05b sensibilita: con vs senza WCFP (dumbbell top 25 famiglie)
f1=r['fam_fisher']; f0=r['fam_fisher_noWCFP']; top=A.family.value_counts().head(25).index
D=pd.DataFrame({'con':f1.loc[top,'tasso%'],'senza':f0.loc[top,'tasso%']}).sort_values('con')
fig,ax=plt.subplots(figsize=(6.3,7)); y=np.arange(len(D))
ax.hlines(y,D.senza,D.con,color=GR,lw=2.2)
ax.scatter(D.senza,y,color=O1,s=30,zorder=3,label=f"senza WCFP (n edibili = {r['counts']['E_noW']:,})".replace(',','.'),edgecolor='white')
ax.scatter(D.con,y,color=G1,s=30,zorder=3,label=f"con WCFP (n edibili = {NE})",edgecolor='white')
ax.set_yticks(y); ax.set_yticklabels(D.index,fontsize=7.5); ax.set_xlim(0,90); ax.set_xlabel('Tasso di edibilità (%)')
ax.legend(frameon=False,fontsize=7.5,loc='lower right'); ax.grid(axis='y',visible=False)
ax.set_title("Analisi di sensibilità: effetto dell'integrazione WCFP\n",loc='center'); ax.text(0.5,1.003,'25 famiglie più ricche della checklist',transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center')
save(fig,'Fig05b_sensibilita_WCFP.png')

# Heatmap famiglia x fonte (% record della famiglia supportati)
top20=A.family.value_counts().head(20).index
X=Ei.merge(A[['row_id','family']],on='row_id'); X=X[X.family.isin(top20)]
H=X.groupby(['family','src']).row_id.nunique().unstack(fill_value=0)
nf=A.family.value_counts()[top20]; Hp=H.div(nf,axis=0).loc[top20]*100
Hp['Qualsiasi fonte']=A[A.family.isin(top20)].groupby('family').edible.mean()[top20]*100
Hp=Hp[list(fs.index)+['Qualsiasi fonte']]; Hp.index=[f'{f} ({nf[f]})' for f in Hp.index]
fig,ax=plt.subplots(figsize=(6.3,6.6))
sns.heatmap(Hp,annot=True,fmt='.0f',cmap=SEQ,vmin=0,vmax=100,linewidths=0.5,linecolor='white',cbar_kws={'label':'% dei record della famiglia'},annot_kws={'fontsize':7},ax=ax)
ax.axvline(len(fs),color='white',lw=4); ax.set_xlabel(''); ax.set_ylabel('')
ax.set_title('Supporto delle fonti di edibilità per famiglia\n',loc='center'); ax.text(0.5,1.005,'20 famiglie più ricche (tra parentesi il numero di record)',transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center')
plt.xticks(rotation=30,ha='right'); save(fig,'Fig07_heatmap_famiglie_fonti.png')

# Heatmap famiglia x forma di crescita: tasso di edibilità
top12=A.family.value_counts().head(12).index; B=A[A.family.isin(top12)&(A.lfc!='Non disponibile')]
Rt=B.pivot_table(index='family',columns='lfc',values='edible',aggfunc='mean')*100; Nn=B.pivot_table(index='family',columns='lfc',values='edible',aggfunc='size')
Rt=Rt.where(Nn>=5); Rt=Rt.loc[top12]; Nn=Nn.reindex_like(Rt)
lab=Rt.round(0).astype('Int64').astype(str).where(Rt.notna(),'')+'\n'+('n='+Nn.fillna(0).astype(int).astype(str)).where(Rt.notna(),'')
cols=[c for c in ['Erbacee perenni','Annuali/bienni','Geofite','Suffrutici','Alberi/arbusti','Rampicanti/lianose','Idrofite/elofite','Parassite/micoeterotrofe','Altro'] if c in Rt.columns and Rt[c].notna().any()]
fig,ax=plt.subplots(figsize=(6.3,5.6))
sns.heatmap(Rt[cols],annot=lab[cols].values,fmt='',cmap=SEQ,vmin=0,vmax=100,linewidths=0.5,linecolor='white',cbar_kws={'label':'tasso di edibilità (%)'},annot_kws={'fontsize':6.3},ax=ax,mask=Rt[cols].isna())
ax.set_facecolor('#f7f7f7'); ax.set_xlabel(''); ax.set_ylabel('')
ax.set_title('Tasso di edibilità per famiglia e forma di crescita\n',loc='center'); ax.text(0.5,1.005,'12 famiglie più ricche; celle con meno di 5 record lasciate vuote',transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center')
plt.xticks(rotation=35,ha='right'); save(fig,'Fig08_heatmap_famiglie_forme.png')

# Habitat IUCN: diverging residual-like plot -> grouped % plus OR
def multibar(key,fname,title,note):
    h=r[key].copy(); base=r[key+'_base']; h=h.sort_values('pct_check',ascending=True)
    fig,ax=plt.subplots(figsize=(6.3,0.42*len(h)+1.5)); y=np.arange(len(h)); w=0.38
    ax.barh(y+w/2,h.pct_check,w,color=G1,label=f'Taxa valutati (n = {base[0]:,})'.replace(',','.'))
    ax.barh(y-w/2,h.pct_ed,w,color=O1,label=f'di cui edibili (n = {base[1]})')
    for i,(a,b,q,o) in enumerate(zip(h.pct_check,h.pct_ed,h.q_BH,h.OR)):
        s='*' if q<0.05 else ''
        ax.text(max(a,b)+1,i,f'OR {it(o,2)}{s}',va='center',fontsize=6.8,color=TX if s else TX2)
    ax.set_yticks(y); ax.set_yticklabels([c[:45] for c in h.classe],fontsize=7.5); ax.set_xlabel('% dei taxa'); ax.set_xlim(0,max(h.pct_check.max(),h.pct_ed.max())*1.25)
    ax.legend(frameon=False,fontsize=7.5,loc='lower right'); ax.grid(axis='y',visible=False)
    ax.set_title(title+'\n',loc='center'); ax.text(0.5,1.005,note,transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center'); save(fig,fname)
multibar('habitat','Fig09_habitat_IUCN.png','Habitat IUCN (livello 1)','Habitats Classification Scheme; Fisher + BH, * = q < 0,05')
multibar('minacce','Fig13_minacce_IUCN.png','Minacce IUCN (livello 1)','Threats Classification Scheme; Fisher + BH, * = q < 0,05')
multibar('forme_IUCN','Fig14_forme_crescita_IUCN.png','Forme di crescita IUCN','Plant Growth Forms Classification Scheme; Fisher + BH, * = q < 0,05')

# Heatmap famiglia x minaccia (taxa edibili e non): % dei taxa con minacce
T=d['T'].copy(); T['lv']=T.code.str.split('_').str[0].astype(int)
TN={1:'1 Svil. residenziale',2:'2 Agricoltura',3:'3 Energia/estrazione',4:'4 Trasporti',5:'5 Uso risorse biol.',6:'6 Disturbo umano',7:'7 Modif. sist. naturali',8:'8 Specie invasive',9:'9 Inquinamento',10:'10 Eventi geologici',11:'11 Clima',12:'12 Altro'}
T=T.merge(A[['row_id','family','edible']],on='row_id'); topf=T.groupby('family').row_id.nunique().sort_values(ascending=False).head(12).index
Z=T[T.family.isin(topf)]; nt=Z.groupby('family').row_id.nunique()
HM=Z.groupby(['family','lv']).row_id.nunique().unstack(fill_value=0).div(nt,axis=0)*100; HM=HM.loc[topf]; HM.columns=[TN[c] for c in HM.columns]
HM.index=[f'{f} ({nt[f]})' for f in HM.index]
fig,ax=plt.subplots(figsize=(6.6,5.4))
sns.heatmap(HM,annot=True,fmt='.0f',cmap=SEQ,vmin=0,vmax=100,linewidths=0.5,linecolor='white',cbar_kws={'label':'% dei taxa con minacce documentate'},annot_kws={'fontsize':6.8},ax=ax)
ax.set_xlabel(''); ax.set_ylabel(''); plt.xticks(rotation=40,ha='right')
ax.set_title('Minacce IUCN per famiglia\n',loc='center'); ax.text(0.5,1.005,'12 famiglie con più taxa con minacce documentate (tra parentesi)',transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center')
save(fig,'Fig15_heatmap_minacce_famiglie.png')
# Heatmap edibili vs non per minaccia (differenza)
nE=T.groupby('edible').row_id.nunique(); Q=T.groupby(['lv','edible']).row_id.nunique().unstack(fill_value=0).div(nE)*100
Q.index=[TN[i] for i in Q.index]; Q.columns=['Non edibili','Edibili']; Q['Differenza (E − NE)']=Q['Edibili']-Q['Non edibili']
fig,axs=plt.subplots(1,2,figsize=(6.3,4.6),gridspec_kw={'width_ratios':[2,1]},sharey=True)
sns.heatmap(Q[['Non edibili','Edibili']],annot=Q[['Non edibili','Edibili']].map(lambda v:it(v)).values,fmt='',cmap=SEQ,vmin=0,vmax=60,linewidths=0.5,linecolor='white',ax=axs[0],cbar=False,annot_kws={'fontsize':7.5})
sns.heatmap(Q[['Differenza (E − NE)']],annot=Q[['Differenza (E − NE)']].map(lambda v:('+' if v>0 else '−' if v<0 else '')+it(abs(v))).values,fmt='',cmap=DIV,center=0,vmin=-15,vmax=15,linewidths=0.5,linecolor='white',ax=axs[1],cbar=False,annot_kws={'fontsize':7.5})
for a in axs: a.set_ylabel(''); a.set_xlabel('')
axs[0].set_title('Minacce IUCN: taxa edibili e non edibili\n',loc='center'); axs[0].text(0.5,1.01,f'% dei taxa con minacce documentate (edibili n = {nE[True]}, non edibili n = {nE[False]})',transform=axs[0].transAxes,fontsize=7.5,color=TX2,ha='center')
save(fig,'Fig16_heatmap_minacce_edibilita.png')

# Elevazione: violin
s=sub.copy(); s['Gruppo']=np.where(s.edible,'Edibili','Non edibili'); s['Ampiezza']=s.rng
L=s.melt(id_vars='Gruppo',value_vars=['upper_elevation_limit','Ampiezza'],var_name='var',value_name='m').dropna()
L['var']=L['var'].map({'upper_elevation_limit':'Limite superiore','Ampiezza':'Ampiezza altitudinale'})
fig,ax=plt.subplots(figsize=(6.3,3.6))
sns.violinplot(data=L,x='var',y='m',hue='Gruppo',palette={'Non edibili':G1,'Edibili':O1},hue_order=['Non edibili','Edibili'],split=True,inner='quart',cut=0,linewidth=0.8,ax=ax,density_norm='width')
el=r['elev']; ax.set_xticks([0,1]); ax.set_xticklabels([f"Limite superiore\nMann-Whitney {fmtp(el['upper_elevation_limit']['p'])}",f"Ampiezza altitudinale\nMann-Whitney {fmtp(el['rng']['p'])}"])
ax.set_xlabel(''); ax.set_ylabel('m s.l.m.'); ax.legend(title='',frameon=False,fontsize=7.5)
ax.set_title('Distribuzione altitudinale (dati ecologici IUCN)\n',loc='center'); ax.text(0.5,1.005,f"taxa con dato: limite sup. {el['upper_elevation_limit']['n_e']+el['upper_elevation_limit']['n_ne']}, ampiezza {el['rng']['n_e']+el['rng']['n_ne']}",transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center')
save(fig,'Fig11_quote_IUCN.png')

# Copertura IUCN/CITES (2x2s) small multiple
fig,axs=plt.subplots(1,3,figsize=(6.3,2.8),sharey=True)
for a,(k,lab) in zip(axs,[('valutata_IUCN','Conservation\nassessment IUCN'),('CITES','In appendice\nCITES'),('fonte_Flora endemica N Italia','Endemiche\n(Flora endemica)')]):
    t=r[k]['table']; v=[t.loc[True,'tasso_edibilita%'] if True in t.index else 0, t.loc[False,'tasso_edibilita%']]
    a.bar(['sì','no'],v,color=[O1,G1],width=0.6)
    for i,x in enumerate(v): a.text(i,x+1.5,f'{it(x)}%',ha='center',fontsize=7.5,color=TX2)
    a.set_title(lab,fontsize=8.5,loc='center'); a.set_ylim(0,100); a.grid(axis='x',visible=False)
    a.text(0.5,-0.28,f"V = {it(r[k]['V'],2)}; {fmtp(r[k]['p'])}",transform=a.transAxes,ha='center',fontsize=7,color=TX2)
axs[0].set_ylabel('tasso di edibilità (%)')
fig.suptitle('Tasso di edibilità secondo copertura IUCN, CITES ed endemismo',x=0.5,y=1.1,ha='center',fontsize=12,fontweight='bold')
save(fig,'Fig17_IUCN_CITES_endemiche.png')

# WCFP: stato in Italia e Francia
W=r['wcfp_it_fr']; lab={'native':'nativa','introduced':'introdotta','assente':'assente','doubtful':'dubbia','extinct':'estinta'}
W=W.rename(index=lab,columns=lab); o=['nativa','introdotta','dubbia','estinta','assente']; W=W.reindex(index=[x for x in o if x in W.index],columns=[x for x in o if x in W.columns]).fillna(0).astype(int)
fig,ax=plt.subplots(figsize=(5,3.6))
sns.heatmap(np.log10(W+1),annot=W.values,fmt='d',cmap=SEQ,linewidths=0.5,linecolor='white',cbar=False,ax=ax,annot_kws={'fontsize':8})
ax.set_ylabel('Francia'); ax.set_xlabel('Italia'); ax.set_title('Stato di presenza WCFP in Francia e in Italia\n',loc='center')
ax.text(0.5,1.01,f'{int(W.values.sum())} record abbinati a WCFP (colore in scala logaritmica)',transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center')
save(fig,'Fig18_WCFP_Italia_Francia.png')
print('ok')
