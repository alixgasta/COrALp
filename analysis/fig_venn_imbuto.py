import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, seaborn as sns, numpy as np, sqlite3
from matplotlib.patches import Rectangle, Polygon, ConnectionPatch
from matplotlib.colors import to_rgb
from matplotlib_venn import venn2
sns.set_theme(style='white',context='paper',font='Liberation Sans')
_V=sns.color_palette('viridis',10); V=[sns.desaturate(c,.75) for c in _V]
G1,O1=V[1],V[6]; TX,TX2='#1f1f1f','#5c5c5c'
def mix(c,w): c=np.array(to_rgb(c)); return tuple(c*(1-w)+w)
f=lambda n: f"{n:,}".replace(',','.')
import sys
c=sqlite3.connect(sys.argv[1] if len(sys.argv)>1 else 'LatinAlps_v9.2.sqlite'); q=lambda s:c.execute(s).fetchone()[0]
inter=q("select count(distinct row_id) from v_evidence where incluso=1 and row_id is not null")
only_es=q("select count(distinct lower(trim(name_parsed_fonte))) from v_evidence where incluso=1 and row_id is null")
db=q("select count(*) from taxon"); only_db=db-inter
# ---------------- Venn (stile delle altre figure: seaborn paper, Liberation Sans, viridis desaturata)
from matplotlib_venn import venn2_circles
fig,ax=plt.subplots(figsize=(6.3,4.4))
v=venn2(subsets=(only_es,only_db,inter),set_labels=('',''),ax=ax)
for rid,col in [('10',O1),('01',G1),('11',V[4])]:
    p=v.get_patch_by_id(rid); p.set_color(col); p.set_alpha(0.85)
venn2_circles(subsets=(only_es,only_db,inter),ax=ax,color='white',linewidth=1.5)
lab={'10':'non presenti\nnel database','01':'senza evidenza\nalimentare','11':'record alimurgici\nin comune'}
for rid in ('10','01','11'):
    t=v.get_label_by_id(rid); n=int(t.get_text()); x,y=t.get_position()
    t.set_text(f(n)); t.set_fontsize(13); t.set_fontweight('bold'); t.set_color('white'); t.set_position((x,y+0.04))
    ax.text(x,y-0.03,lab[rid],ha='center',va='top',fontsize=7.5,color='white')
from matplotlib.patches import Patch as _P
ax.legend(handles=[_P(fc=O1,label=f'edible_summary ({f(only_es+inter)} voci alimurgiche)'),_P(fc=G1,label=f'Database LatinAlps v9.2 ({f(db)} record)')],loc='upper center',bbox_to_anchor=(0.5,0.0),ncol=2,frameon=False,fontsize=7.5)
ax.set_title('Evidenze alimurgiche e record del database\n',loc='center',fontweight='bold',fontsize=12)
ax.text(0.5,1.0,f'{f(inter)} record alimurgici in comune su {f(db)} record della checklist',transform=ax.transAxes,fontsize=7.5,color=TX2,ha='center',va='bottom')
fig.savefig('fig/Fig23_venn_edible_summary.png',dpi=300,bbox_inches='tight'); plt.close(fig)
# ---------------- Figura 2: imbuto + esito con ingrandimento
st=[('Record in ingresso',8985,V[1]),('Attestazioni dopo la pulizia',8963,V[3]),('Registrazioni della checklist',5457,V[5])]
drops=['−22: duplicati e record al rango\ndi genere o famiglia','−3.506: nomi riferiti allo\nstesso taxon accorpati']
fig=plt.figure(figsize=(7.2,5.6)); ax=fig.add_axes([0,0.45,1,0.55]); bx=fig.add_axes([0.06,0.0,0.9,0.40])
H,G=0.7,0.32; mx=8985; y=0
for i,(lab,v_,col) in enumerate(st):
    w=0.15+0.85*v_/mx
    ax.add_patch(Rectangle((-w/2,y-H),w,H,fc=col,ec='white'))
    ax.text(0,y-H/2+0.12,f(v_),ha='center',va='center',color='white',fontsize=15,fontweight='bold')
    ax.text(0,y-H/2-0.2,lab,ha='center',va='center',color='white',fontsize=9.5)
    if i<2:
        w2=0.15+0.85*st[i+1][1]/mx
        ax.add_patch(Polygon([(-w/2,y-H),(w/2,y-H),(w2/2,y-H-G),(-w2/2,y-H-G)],fc='#eeeeee',ec='none'))
        ax.text(0.55,y-H-G/2,drops[i],ha='left',va='center',fontsize=8.5,color=TX2)
    y-=H+G
ax.set_xlim(-0.6,1.15); ax.set_ylim(y+G-0.05,0.05); ax.axis('off')
# esito: barra principale + ingrandimento degli altri esiti
oc=[('Conflitto WCVP/WFO\nrisolto su WCVP',448,V[7]),('Non risolte',39,'#9e9e9e'),('Ibridi artificiali\no biotipi',15,V[8]),('Corrette\nmanualmente',9,V[3])]
oth=sum(v for _,v,_ in oc)
bx.set_xlim(0,1); bx.set_ylim(-0.25,2.6); bx.axis('off')
bx.text(0.5,2.55,'Esito della riconciliazione tassonomica delle 5.457 registrazioni',ha='center',va='top',fontsize=9.5,fontweight='bold',color=TX)
a=4946/5457
bx.add_patch(Rectangle((0,1.45),a,0.6,fc=V[5],ec='white',lw=1.5)); bx.text(a/2,1.75,'Confermate senza conflitti: 4.946 (90,6%)',ha='center',va='center',color='white',fontsize=9,fontweight='bold')
bx.add_patch(Rectangle((a,1.45),1-a,0.6,fc=mix(G1,.45),ec='white',lw=1.5)); bx.text(a+(1-a)/2,1.75,f'altri\n{oth}',ha='center',va='center',color='white',fontsize=8,fontweight='bold')
# ingrandimento
bx.add_patch(Polygon([(a,1.45),(1,1.45),(1,0.95),(0,0.95)],fc='#eeeeee',ec='none'))
x=0
for lab,v_,col in oc:
    w=v_/oth; bx.add_patch(Rectangle((x,0.35),w,0.6,fc=col,ec='white',lw=1.5))
    if w>0.2: bx.text(x+w/2,0.65,f'{lab.replace(chr(10)," ")}: {v_}',ha='center',va='center',color='white',fontsize=8.5,fontweight='bold')
    x+=w
from matplotlib.patches import Patch
bx.legend(handles=[Patch(fc=col,label=f'{lab.replace(chr(10)," ")} ({v_})') for lab,v_,col in oc],loc='upper center',bbox_to_anchor=(0.5,0.28),bbox_transform=bx.transData,ncol=4,frameon=False,fontsize=7.8,handlelength=1.2,columnspacing=1.2)
bx.text(1,0.98,f'ingrandimento dei {oth} casi non confermati automaticamente',ha='right',va='bottom',fontsize=7.8,color=TX2,style='italic')
fig.savefig('fig/Fig01b_riconciliazione.png',dpi=300,bbox_inches='tight'); plt.close(fig)
