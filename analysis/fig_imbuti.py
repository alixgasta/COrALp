import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, seaborn as sns, numpy as np
sns.set_theme(style='whitegrid',context='paper',font='Liberation Sans',rc={'axes.edgecolor':'#cccccc','axes.linewidth':0.8,'grid.color':'#d9d9d9','axes.titleweight':'bold','axes.titlesize':12})
V=[sns.desaturate(c,.75) for c in sns.color_palette('viridis',10)]
TX,TX2='#1f1f1f','#5c5c5c'
f=lambda n: f"{n:,}".replace(',','.')
def funnel(ax,steps,cols,title,sub,notes=None):
    mx=steps[0][1]
    for i,(lab,v) in enumerate(steps):
        w=v/mx
        ax.barh(i,w,left=(1-w)/2,height=0.72,color=cols[i],edgecolor='white')
        ax.text(0.5,i,f(v),ha='center',va='center',color='white',fontsize=12,fontweight='bold')
        ax.text(-0.02,i,lab,ha='right',va='center',fontsize=9.5,color=TX)
        if notes and notes[i]: ax.text(1.02,i,notes[i],ha='left',va='center',fontsize=8.5,color=TX2)
    ax.set_ylim(len(steps)-0.4,-0.6); ax.set_xlim(0,1); ax.axis('off')
    ax.set_title(title+'\n',loc='center'); ax.text(0.5,1.02,sub,transform=ax.transAxes,ha='center',fontsize=8.5,color=TX2)
# 1. riconciliazione
fig,(a1,a2)=plt.subplots(1,2,figsize=(11,3.6),gridspec_kw={'width_ratios':[1.25,1]})
funnel(a1,[('Record in ingresso',8985),('Attestazioni dopo\nla pulizia',8963),('Registrazioni\nriconciliate',5457)],[V[1],V[3],V[5]],
       'Dalla raccolta dei dati alla checklist','Quattro dataset sorgente, riconciliati su WCVP e WFO',
       [None,'duplicati e record al rango\ndi genere o famiglia rimossi','nomi riferiti allo stesso\ntaxon accorpati'])
oc=[('Confermate senza conflitti',4946),('Conflitto WCVP/WFO\nrisolto su WCVP',448),('Non risolte',39),('Ibridi artificiali\no biotipi',15),('Corrette manualmente',9)]
y=np.arange(len(oc)); vals=[v for _,v in oc]
a2.barh(y,vals,color=[V[5],V[7],'#bdbdbd',V[8],V[3]],height=0.65)
for yi,v in zip(y,vals): a2.text(v+60,yi,f(v),va='center',fontsize=9,color=TX)
a2.set_yticks(y); a2.set_yticklabels([l for l,_ in oc],fontsize=9); a2.invert_yaxis(); a2.set_xlim(0,5800)
a2.set_xlabel('Registrazioni'); a2.set_title('Esito della riconciliazione\n',loc='center')
a2.text(0.5,1.02,'5.457 registrazioni della versione v9.2',transform=a2.transAxes,ha='center',fontsize=8.5,color=TX2)
plt.tight_layout(w_pad=4); fig.savefig('fig/Fig01b_riconciliazione.png',dpi=300,bbox_inches='tight'); plt.close(fig)
# 2. COrALp
steps=[('Record alimurgici',2199),('Esclusi i taxa in\nappendice CITES',2129),("Esclusi i taxa del\nsolo Allegato D",2124),('Esclusi i taxa\nCR, EN o VU',2112),('Esclusi i taxa\nsegnalati come tossici',2046),('Supportati da almeno\ndue gruppi di fonti',1226)]
notes=[None,'−70 (52 orchidee)','−5 (es. Arnica montana,\nGentiana lutea)','−12','−66','−820']
fig,ax=plt.subplots(figsize=(8.5,4.6))
funnel(ax,steps,[V[1],V[2],V[3],V[4],V[5],V[7]],'Dai record alimurgici ai candidati per COrALp','Filtri conservazionistici e di affidabilità applicati in sequenza',notes)
fig.savefig('fig/Fig22_imbuto_COrALp.png',dpi=300,bbox_inches='tight'); plt.close(fig)
print('ok')
